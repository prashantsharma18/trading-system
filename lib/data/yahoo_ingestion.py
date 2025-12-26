"""
Yahoo Finance ingestion module.

Fetches cross-asset data (USD/INR, Crude Oil, Gold, Global Indices)
using yfinance library (free, no API key required).
"""

import logging
from datetime import datetime
from typing import Optional

import polars as pl
import yfinance as yf

from lib.config import get_settings
from lib.data.base import DataSource
from lib.database import db, text

logger = logging.getLogger(__name__)
settings = get_settings()


class YahooFinanceIngestion(DataSource):
    """
    Ingest cross-asset data from Yahoo Finance.

    Supported assets:
    - USD/INR currency pair
    - Crude Oil (Brent)
    - Gold
    - S&P 500 (for global sentiment)
    - Nifty 50 (for validation against NSE data)
    """

    # Yahoo Finance ticker symbols
    TICKERS = {
        "USDINR": "USDINR=X",        # USD/INR currency
        "GOLD": "GC=F",               # Gold Futures
        "CRUDE": "BZ=F",              # Brent Crude Oil Futures
        "SPX": "^GSPC",               # S&P 500
        "NIFTY50": "^NSEI",           # Nifty 50
        "VIX": "^VIX",                # VIX (market volatility)
    }

    def __init__(self):
        super().__init__(source_name="yahoo_finance")

    def fetch_data(self, start_date: datetime, end_date: datetime) -> pl.DataFrame:
        """
        Fetch cross-asset data from Yahoo Finance.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Polars DataFrame with OHLCV data for all tickers
        """
        all_data = []

        for asset_name, ticker in self.TICKERS.items():
            try:
                self.logger.info(f"Fetching data for {asset_name} ({ticker})")

                # Download data using yfinance
                data = yf.download(
                    ticker,
                    start=start_date.strftime("%Y-%m-%d"),
                    end=end_date.strftime("%Y-%m-%d"),
                    progress=False,
                    auto_adjust=True  # Adjust for splits and dividends
                )

                if data.empty:
                    self.logger.warning(f"No data fetched for {asset_name}")
                    continue

                # Reset index to make Date a column
                data = data.reset_index()

                # Convert to Polars DataFrame
                df = pl.from_pandas(data)

                # Add asset name
                df = df.with_columns(pl.lit(asset_name).alias("asset_name"))

                # Rename columns to match our schema
                column_mapping = {
                    "Date": "time",
                    "Open": "open",
                    "High": "high",
                    "Low": "low",
                    "Close": "close",
                    "Volume": "volume"
                }

                # Only rename columns that exist
                existing_cols = {k: v for k, v in column_mapping.items() if k in df.columns}
                df = df.rename(existing_cols)

                all_data.append(df)

                self.logger.info(f"Fetched {len(df)} rows for {asset_name}")

            except Exception as e:
                self.logger.error(f"Error fetching {asset_name}: {e}")
                continue

        if not all_data:
            self.logger.warning("No data fetched for any ticker")
            return pl.DataFrame()

        # Concatenate all dataframes
        combined_df = pl.concat(all_data)

        self.logger.info(f"Total rows fetched: {len(combined_df)}")

        return combined_df

    def validate_data(self, df: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
        """
        Validate Yahoo Finance data.

        Checks:
        - Required columns present
        - No null values in critical columns
        - OHLC relationships
        - Valid dates

        Args:
            df: DataFrame to validate

        Returns:
            Tuple of (validated_df, list_of_issues)
        """
        issues = []

        # Required columns
        required_cols = ["time", "asset_name", "open", "high", "low", "close"]

        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return pl.DataFrame(), issues

        # Remove rows with null values in critical columns
        critical_cols = ["time", "asset_name", "open", "high", "low", "close"]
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

        # Validate volume (if present) - some assets may not have volume
        if "volume" in df.columns:
            # Replace null volumes with 0
            df = df.with_columns(pl.col("volume").fill_null(0))

        self.logger.info(f"Validation complete: {len(df)} valid rows, {len(issues)} issues found")

        return df, issues

    def transform_data(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Transform Yahoo data to match raw_data.cross_asset schema.

        Schema (based on actual table):
        - time: timestamp
        - asset: varchar(20) (USDINR, GOLD, CRUDE, etc.)
        - price: numeric(12,4) (using close price)

        Args:
            df: Validated DataFrame

        Returns:
            Transformed DataFrame
        """
        # Select and cast columns - using close price as the main price
        transformed = df.select([
            pl.col("time").cast(pl.Datetime),
            pl.col("asset_name").alias("asset"),  # Rename to match schema
            pl.col("close").cast(pl.Float64).alias("price")
        ])

        self.logger.info(f"Transformed {len(transformed)} rows")

        return transformed

    def _load_to_database(self, df: pl.DataFrame) -> int:
        """
        Load data to raw_data.cross_asset table.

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

                # Bulk insert with conflict handling (matching actual schema)
                query = text("""
                    INSERT INTO raw_data.cross_asset (
                        time, asset, price
                    ) VALUES (
                        :time, :asset, :price
                    )
                    ON CONFLICT (time, asset)
                    DO UPDATE SET
                        price = EXCLUDED.price
                """)

                session.execute(query, records)
                session.commit()

                self.logger.info(f"Loaded {len(records)} rows to database")

                return len(records)

        except Exception as e:
            self.logger.error(f"Error loading data to database: {e}")
            raise
