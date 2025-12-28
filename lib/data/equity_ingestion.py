"""
Equity data ingestion using NSE Archives and Yahoo Finance.

Primary: NSE Archives (bhav copies) - Most reliable
Fallback: Yahoo Finance with curl_cffi - For missing data
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List

import polars as pl
from sqlalchemy import text

from lib.data.base import DataSource
from lib.data_sources.nse_data_fetcher import NSEDataFetcher
from lib.data_sources.yahoo_fetcher import YahooFetcher
from lib.database import db
from lib.config.universe_manager import UniverseManager

logger = logging.getLogger(__name__)


class EquityDataIngestion(DataSource):
    """
    Ingest daily OHLCV data for equity instruments.

    Uses NSE Archives as primary source with Yahoo Finance as fallback.
    """

    def __init__(self, use_yahoo_fallback: bool = True, use_batch_fetch: bool = True, cache_dir: Optional[str] = None, symbols: Optional[List[str]] = None):
        """
        Initialize equity data ingestion.

        Args:
            use_yahoo_fallback: Whether to use Yahoo Finance for missing data
            use_batch_fetch: Whether to use batch fetching (much faster for multiple symbols)
            cache_dir: Directory to cache Bhav Copies (None = no caching, recommended: /tmp/nse_cache)
            symbols: List of symbols to fetch (None = will use universe config)
        """
        super().__init__(source_name="equity_ohlcv")
        self.nse_fetcher = NSEDataFetcher(cache_dir=cache_dir)
        self.yahoo_fetcher = YahooFetcher() if use_yahoo_fallback else None
        self.use_yahoo_fallback = use_yahoo_fallback
        self.use_batch_fetch = use_batch_fetch
        self._symbols = symbols  # Store symbols for fetch_data to use

    def fetch_data(
        self,
        start_date: datetime,
        end_date: datetime,
        symbols: Optional[List[str]] = None,
        universe: Optional[str] = None
    ) -> pl.DataFrame:
        """
        Fetch OHLCV data for equity symbols.

        Args:
            start_date: Start date
            end_date: End date
            symbols: List of symbols to fetch (overrides universe if provided)
            universe: Universe name from config (e.g., 'standard_trading', 'midcap_focus')

        Returns:
            Polars DataFrame with OHLCV data
        """
        # Get symbols list - use parameter, then instance variable, then universe
        if symbols is None:
            symbols = self._symbols

        if symbols is None:
            # Load from universe configuration
            try:
                universe_mgr = UniverseManager()
                symbols = universe_mgr.get_universe_symbols(universe)
                self.logger.info(f"Loaded {len(symbols)} symbols from universe: '{universe or universe_mgr.active_universe}'")
            except Exception as e:
                self.logger.error(f"Failed to load universe: {e}")
                # Fallback to Nifty 50
                self.logger.info("Falling back to Nifty 50...")
                symbols = self.nse_fetcher.get_nifty50_symbols()

            if not symbols:
                self.logger.error("Failed to fetch symbols")
                return pl.DataFrame()

        self.logger.info(f"Fetching data for {len(symbols)} symbols from {start_date.date()} to {end_date.date()}")

        all_data = []

        # Use batch fetching if enabled and we have multiple symbols
        if self.use_batch_fetch and len(symbols) > 1:
            self.logger.info(f"Using batch fetch mode (optimized for {len(symbols)} symbols)")

            # Batch fetch from NSE
            results_dict = self.nse_fetcher.fetch_historical_data_batch(symbols, start_date, end_date)

            # Track which symbols succeeded and which failed
            successful_symbols = set(results_dict.keys())
            failed_symbols = set(symbols) - successful_symbols

            # Add NSE data source tag and collect results
            for symbol, df in results_dict.items():
                if df is not None and not df.is_empty():
                    df = df.with_columns(pl.lit("nse_bhav").alias("data_source"))
                    all_data.append(df)

            # Fallback to Yahoo Finance for failed symbols if enabled
            if failed_symbols and self.use_yahoo_fallback:
                self.logger.info(f"Fetching {len(failed_symbols)} failed symbols from Yahoo Finance...")
                for symbol in failed_symbols:
                    self.logger.info(f"  Yahoo fallback: {symbol}")
                    df = self.yahoo_fetcher.fetch_equity_history(symbol, start_date, end_date)

                    if df is not None and not df.is_empty():
                        df = df.with_columns(pl.lit("yahoo").alias("data_source"))
                        all_data.append(df)
                    else:
                        self.logger.warning(f"Failed to fetch data for {symbol} from both NSE and Yahoo")

        else:
            # Sequential fetch (original behavior, for single symbol or when batch disabled)
            self.logger.info("Using sequential fetch mode")

            for i, symbol in enumerate(symbols, 1):
                self.logger.info(f"Progress: {i}/{len(symbols)} - {symbol}")

                # Try NSE Archives first
                df = self.nse_fetcher.fetch_historical_data(symbol, start_date, end_date)

                # Fallback to Yahoo Finance if NSE failed and fallback is enabled
                if (df is None or df.is_empty()) and self.use_yahoo_fallback:
                    self.logger.warning(f"NSE fetch failed for {symbol}, trying Yahoo Finance...")
                    df = self.yahoo_fetcher.fetch_equity_history(symbol, start_date, end_date)

                    # Mark data source as Yahoo
                    if df is not None and not df.is_empty():
                        df = df.with_columns(pl.lit("yahoo").alias("data_source"))

                if df is not None and not df.is_empty():
                    # Mark NSE data source
                    if "data_source" not in df.columns:
                        df = df.with_columns(pl.lit("nse_bhav").alias("data_source"))

                    all_data.append(df)
                else:
                    self.logger.warning(f"Failed to fetch data for {symbol}")

        if not all_data:
            self.logger.warning("No data fetched for any symbol")
            return pl.DataFrame()

        # Concatenate all dataframes
        combined_df = pl.concat(all_data)

        self.logger.info(f"Fetched {len(combined_df)} total rows for {len(all_data)} symbols")

        return combined_df

    def validate_data(self, df: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
        """
        Validate OHLCV data.

        Checks:
        - Required columns present
        - No null values in critical columns
        - OHLC relationships (High >= Low, etc.)
        - Positive volume
        - Valid date range

        Args:
            df: DataFrame to validate

        Returns:
            Tuple of (validated_df, list_of_issues)
        """
        issues = []

        if df.is_empty():
            return df, issues

        # Check required columns
        required_cols = ["time", "symbol", "open", "high", "low", "close", "volume", "data_source"]
        missing_cols = [col for col in required_cols if col not in df.columns]

        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return pl.DataFrame(), issues

        original_count = len(df)

        # Remove rows with null values in critical columns
        critical_cols = ["symbol", "open", "high", "low", "close", "volume"]
        before_null_filter = len(df)

        for col in critical_cols:
            df = df.filter(pl.col(col).is_not_null())

        null_filtered = before_null_filter - len(df)
        if null_filtered > 0:
            issues.append(f"Removed {null_filtered} rows with null values")

        # Validate OHLC relationships
        invalid_ohlc = df.filter(
            (pl.col("high") < pl.col("low")) |
            (pl.col("open") > pl.col("high")) |
            (pl.col("open") < pl.col("low")) |
            (pl.col("close") > pl.col("high")) |
            (pl.col("close") < pl.col("low"))
        )

        if len(invalid_ohlc) > 0:
            issues.append(f"Found {len(invalid_ohlc)} rows with invalid OHLC relationships")
            df = df.filter(
                (pl.col("high") >= pl.col("low")) &
                (pl.col("open") <= pl.col("high")) &
                (pl.col("open") >= pl.col("low")) &
                (pl.col("close") <= pl.col("high")) &
                (pl.col("close") >= pl.col("low"))
            )

        # Validate positive volume
        invalid_volume = df.filter(pl.col("volume") < 0)
        if len(invalid_volume) > 0:
            issues.append(f"Found {len(invalid_volume)} rows with negative volume")
            df = df.filter(pl.col("volume") >= 0)

        # Remove exact duplicates (same symbol, time)
        before_dedup = len(df)
        df = df.unique(subset=["symbol", "time"], keep="first")
        deduped = before_dedup - len(df)

        if deduped > 0:
            issues.append(f"Removed {deduped} duplicate rows")

        self.logger.info(
            f"Validation complete: {len(df)}/{original_count} rows valid "
            f"({len(issues)} issues found)"
        )

        return df, issues

    def transform_data(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Transform data to match market_data.equity_ohlcv schema.

        Args:
            df: Validated DataFrame

        Returns:
            Transformed DataFrame
        """
        if df.is_empty():
            return df

        # Ensure time column is datetime with timezone
        df = df.with_columns([
            pl.col("time").cast(pl.Datetime("us")).alias("time")
        ])

        # Calculate delivery percentage if delivery_volume exists
        if "delivery_volume" in df.columns:
            df = df.with_columns([
                (pl.col("delivery_volume") / pl.col("volume") * 100).alias("delivery_percent")
            ])
        else:
            # If no delivery data, add null columns
            df = df.with_columns([
                pl.lit(None).cast(pl.Int64).alias("delivery_volume"),
                pl.lit(None).cast(pl.Float64).alias("delivery_percent")
            ])

        # Select and order columns for database insertion
        transformed = df.select([
            "time",
            "symbol",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "delivery_volume",
            "delivery_percent",
            "data_source"
        ])

        self.logger.info(f"Transformed {len(transformed)} rows")

        return transformed

    def _load_to_database(self, df: pl.DataFrame) -> int:
        """
        Load data to market_data.equity_ohlcv table.

        Uses INSERT ... ON CONFLICT DO UPDATE to handle duplicates.

        Args:
            df: Transformed DataFrame

        Returns:
            Number of rows loaded
        """
        if df.is_empty():
            return 0

        try:
            with db.get_session() as session:
                # Convert Polars DataFrame to list of dicts
                records = df.to_dicts()

                # Bulk insert with conflict handling
                query = text("""
                    INSERT INTO market_data.equity_ohlcv (
                        time, symbol, open, high, low, close, volume,
                        delivery_volume, delivery_percent, data_source
                    ) VALUES (
                        :time, :symbol, :open, :high, :low, :close, :volume,
                        :delivery_volume, :delivery_percent, :data_source
                    )
                    ON CONFLICT (symbol, time)
                    DO UPDATE SET
                        open = EXCLUDED.open,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        close = EXCLUDED.close,
                        volume = EXCLUDED.volume,
                        delivery_volume = EXCLUDED.delivery_volume,
                        delivery_percent = EXCLUDED.delivery_percent,
                        data_source = EXCLUDED.data_source
                """)

                # Execute in batches to avoid memory issues
                batch_size = 1000
                total_inserted = 0

                for i in range(0, len(records), batch_size):
                    batch = records[i:i + batch_size]
                    session.execute(query, batch)
                    total_inserted += len(batch)

                session.commit()

                self.logger.info(f"Loaded {total_inserted} rows to database")

                return total_inserted

        except Exception as e:
            self.logger.error(f"Error loading data to database: {e}")
            raise

    def update_symbols_table(self, symbols: List[str]):
        """
        Update market_data.symbols table with symbol metadata.

        Args:
            symbols: List of symbols to update
        """
        try:
            with db.get_session() as session:
                for symbol in symbols:
                    query = text("""
                        INSERT INTO market_data.symbols (
                            symbol, instrument_type, exchange, is_active
                        ) VALUES (
                            :symbol, 'equity', 'NSE', TRUE
                        )
                        ON CONFLICT (symbol)
                        DO UPDATE SET
                            is_active = TRUE,
                            updated_at = NOW()
                    """)

                    session.execute(query, {"symbol": symbol})

                session.commit()

                self.logger.info(f"Updated {len(symbols)} symbols in symbols table")

        except Exception as e:
            self.logger.error(f"Error updating symbols table: {e}")


def backfill_historical_data(
    start_date: datetime,
    end_date: datetime,
    symbols: Optional[List[str]] = None,
    use_yahoo_fallback: bool = True,
    use_batch_fetch: bool = True,
    cache_dir: Optional[str] = "/tmp/nse_cache"
):
    """
    Backfill historical equity data.

    Args:
        start_date: Start date for backfill
        end_date: End date for backfill
        symbols: List of symbols (None = Nifty 50)
        use_yahoo_fallback: Whether to use Yahoo Finance fallback
        use_batch_fetch: Whether to use batch fetching (much faster, recommended)
        cache_dir: Directory to cache Bhav Copies (None = no caching, default: /tmp/nse_cache)

    Returns:
        IngestionResult
    """
    logger.info(f"Starting historical backfill from {start_date.date()} to {end_date.date()}")

    # Fetch symbols if not provided
    if symbols is None:
        nse_fetcher = NSEDataFetcher()
        symbols = nse_fetcher.get_nifty50_symbols()

    ingestion = EquityDataIngestion(
        use_yahoo_fallback=use_yahoo_fallback,
        use_batch_fetch=use_batch_fetch,
        cache_dir=cache_dir,
        symbols=symbols
    )

    # Update symbols table
    ingestion.update_symbols_table(symbols)

    # Run ingestion (symbols are passed via fetch_data internally)
    result = ingestion.ingest(start_date, end_date)

    # Log result
    ingestion.log_ingestion_result(result)

    logger.info(
        f"Backfill completed: {result.rows_ingested} rows ingested, "
        f"{result.rows_failed} rows failed, "
        f"duration: {result.duration_seconds:.2f}s"
    )

    return result


def update_daily_data(
    date: Optional[datetime] = None,
    symbols: Optional[List[str]] = None,
    use_yahoo_fallback: bool = True,
    use_batch_fetch: bool = True,
    cache_dir: Optional[str] = "/tmp/nse_cache"
):
    """
    Update daily equity data for a specific date.

    Args:
        date: Date to update (None = yesterday)
        symbols: List of symbols (None = Nifty 50)
        use_yahoo_fallback: Whether to use Yahoo Finance fallback
        use_batch_fetch: Whether to use batch fetching (much faster, recommended)
        cache_dir: Directory to cache Bhav Copies (None = no caching, default: /tmp/nse_cache)

    Returns:
        IngestionResult
    """
    if date is None:
        date = datetime.now() - timedelta(days=1)

    logger.info(f"Updating daily data for {date.date()}")

    # Fetch symbols if not provided
    if symbols is None:
        nse_fetcher = NSEDataFetcher()
        symbols = nse_fetcher.get_nifty50_symbols()

    ingestion = EquityDataIngestion(
        use_yahoo_fallback=use_yahoo_fallback,
        use_batch_fetch=use_batch_fetch,
        cache_dir=cache_dir,
        symbols=symbols
    )

    # Update symbols table
    ingestion.update_symbols_table(symbols)

    # Run ingestion for single day (symbols are passed via fetch_data internally)
    result = ingestion.ingest(date, date)

    # Log result
    ingestion.log_ingestion_result(result)

    logger.info(
        f"Daily update completed: {result.rows_ingested} rows ingested, "
        f"{result.rows_failed} rows failed"
    )

    return result
