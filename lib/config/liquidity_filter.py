"""
Liquidity Filter Module

Filters stock universes based on trading liquidity metrics.
Used to select the most liquid stocks from large indices (e.g., Nifty 500).

Key Metrics:
- Average daily dollar volume (close × volume)
- Average daily volume (shares traded)
- Market capitalization (from fundamentals)

Usage:
    from lib.config.liquidity_filter import LiquidityFilter

    filter = LiquidityFilter(lookback_days=60)
    liquid_stocks = filter.get_liquid_stocks(
        index_name='NIFTY 500',
        top_n=250,
        min_volume=100_000
    )
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import polars as pl

from lib.database import db, text
from lib.config.universe_manager import UniverseManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LiquidityFilter:
    """
    Filter stocks by liquidity metrics.

    Primary metric: Average daily dollar volume (close × volume)
    Secondary filters: Minimum volume, minimum market cap
    """

    def __init__(self, lookback_days: int = 60):
        """
        Initialize liquidity filter.

        Args:
            lookback_days: Number of days to calculate average liquidity metrics (default: 60)
        """
        self.lookback_days = lookback_days
        self.universe_manager = UniverseManager()

    def calculate_average_dollar_volume(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> pl.DataFrame:
        """
        Calculate average daily dollar volume for given symbols over date range.

        Args:
            symbols: List of stock symbols
            start_date: Start date for calculation
            end_date: End date for calculation

        Returns:
            Polars DataFrame with columns: [symbol, avg_dollar_volume, avg_volume, trading_days]
        """
        if not symbols:
            logger.warning("No symbols provided for liquidity calculation")
            return pl.DataFrame()

        logger.info(f"Calculating liquidity for {len(symbols)} symbols")
        logger.info(f"Period: {start_date.date()} to {end_date.date()} ({self.lookback_days} days)")

        # Build SQL query
        symbols_list = "', '".join(symbols)
        query = text(f"""
            SELECT
                symbol,
                AVG(close * volume) as avg_dollar_volume,
                AVG(volume) as avg_volume,
                COUNT(*) as trading_days
            FROM market_data.equity_ohlcv
            WHERE symbol IN ('{symbols_list}')
              AND time >= :start_date
              AND time <= :end_date
              AND volume > 0
              AND close > 0
            GROUP BY symbol
            ORDER BY avg_dollar_volume DESC
        """)

        # Execute query
        with db.get_session() as session:
            result = session.execute(
                query,
                {"start_date": start_date, "end_date": end_date}
            )
            rows = result.fetchall()

        if not rows:
            logger.warning("No liquidity data found")
            return pl.DataFrame()

        # Convert to Polars DataFrame
        df = pl.DataFrame({
            "symbol": [row[0] for row in rows],
            "avg_dollar_volume": [float(row[1]) for row in rows],
            "avg_volume": [float(row[2]) for row in rows],
            "trading_days": [int(row[3]) for row in rows]
        })

        logger.info(f"Calculated liquidity for {len(df)} symbols")
        logger.info(f"Top 5 by dollar volume: {df.head(5)['symbol'].to_list()}")

        return df

    def get_fundamentals_data(self, symbols: List[str]) -> pl.DataFrame:
        """
        Get latest fundamental data for symbols (market cap, etc.).

        Args:
            symbols: List of stock symbols

        Returns:
            Polars DataFrame with columns: [symbol, market_cap]
        """
        if not symbols:
            return pl.DataFrame()

        symbols_list = "', '".join(symbols)
        query = text(f"""
            SELECT DISTINCT ON (symbol)
                symbol,
                market_cap
            FROM market_data.fundamentals
            WHERE symbol IN ('{symbols_list}')
            ORDER BY symbol, as_of_date DESC
        """)

        with db.get_session() as session:
            result = session.execute(query)
            rows = result.fetchall()

        if not rows:
            logger.warning("No fundamental data found")
            return pl.DataFrame()

        df = pl.DataFrame({
            "symbol": [row[0] for row in rows],
            "market_cap": [float(row[1]) if row[1] else 0.0 for row in rows]
        })

        return df

    def get_liquid_stocks(
        self,
        index_name: str = 'NIFTY 500',
        top_n: int = 250,
        min_volume: float = 100_000,
        min_market_cap: float = 1000,  # crores
        as_of_date: Optional[datetime] = None
    ) -> List[str]:
        """
        Get top N most liquid stocks from an index.

        Args:
            index_name: Index to filter from (e.g., 'NIFTY 500', 'NIFTY 200')
            top_n: Number of stocks to return (default: 250)
            min_volume: Minimum average daily volume in shares (default: 100,000)
            min_market_cap: Minimum market cap in crores (default: 1,000)
            as_of_date: Date to calculate liquidity as of (default: today)

        Returns:
            List of symbols sorted by liquidity (most liquid first)
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"LIQUIDITY FILTER: Selecting top {top_n} stocks from {index_name}")
        logger.info(f"{'='*80}")

        # Set date range
        if as_of_date is None:
            as_of_date = datetime.now()

        end_date = as_of_date
        start_date = end_date - timedelta(days=self.lookback_days)

        # Get index constituents
        logger.info(f"\n1. Fetching {index_name} constituents...")

        # For Nifty 500, get all symbols from equity_ohlcv table
        # (since we backfilled all Nifty 500 stocks)
        if index_name.upper() in ['NIFTY 500', 'NIFTY500', 'NIFTY_500']:
            logger.info("   Using all symbols from equity_ohlcv (Nifty 500 backfill)")
            query = text("""
                SELECT DISTINCT symbol
                FROM market_data.equity_ohlcv
                WHERE time >= :start_date
                ORDER BY symbol
            """)

            with db.get_session() as session:
                result = session.execute(
                    query,
                    {"start_date": start_date}
                )
                symbols = [row[0] for row in result.fetchall()]

            logger.info(f"   Found {len(symbols)} symbols with data since {start_date.date()}")

        else:
            # Try index_members table first
            index_name_normalized = index_name.upper().replace(' ', '')
            query = text("""
                SELECT DISTINCT symbol
                FROM market_data.index_members
                WHERE index_name = :index_name
                  AND (removed_date IS NULL OR removed_date > :as_of_date)
                ORDER BY symbol
            """)

            with db.get_session() as session:
                result = session.execute(
                    query,
                    {"index_name": index_name_normalized, "as_of_date": as_of_date}
                )
                symbols = [row[0] for row in result.fetchall()]

            if not symbols:
                logger.warning(f"No symbols found for index: {index_name}")
                logger.info("Attempting to fetch from UniverseManager...")

                # Fallback to UniverseManager
                try:
                    symbols = self.universe_manager.get_index_members(index_name)
                except Exception as e:
                    logger.error(f"Failed to get symbols: {e}")
                    return []

            logger.info(f"   Found {len(symbols)} symbols in {index_name}")

        # Calculate liquidity metrics
        logger.info(f"\n2. Calculating liquidity metrics...")
        liquidity_df = self.calculate_average_dollar_volume(symbols, start_date, end_date)

        if liquidity_df.is_empty():
            logger.error("No liquidity data available")
            return []

        # Apply volume filter
        logger.info(f"\n3. Applying filters...")
        logger.info(f"   Min average volume: {min_volume:,.0f} shares/day")

        filtered_df = liquidity_df.filter(pl.col("avg_volume") >= min_volume)
        logger.info(f"   After volume filter: {len(filtered_df)} stocks")

        # Get fundamentals data
        logger.info(f"\n4. Fetching fundamental data...")
        fundamentals_df = self.get_fundamentals_data(filtered_df["symbol"].to_list())

        if not fundamentals_df.is_empty():
            # Merge with fundamentals
            filtered_df = filtered_df.join(fundamentals_df, on="symbol", how="left")

            # Fill missing market caps with 0
            filtered_df = filtered_df.with_columns([
                pl.col("market_cap").fill_null(0.0)
            ])

            # Apply market cap filter
            logger.info(f"   Min market cap: ₹{min_market_cap:,.0f} crores")
            initial_count = len(filtered_df)
            filtered_df = filtered_df.filter(
                (pl.col("market_cap") >= min_market_cap) | (pl.col("market_cap") == 0.0)
            )
            removed = initial_count - len(filtered_df)
            if removed > 0:
                logger.info(f"   Removed {removed} stocks below market cap threshold")
        else:
            logger.warning("   No fundamental data available, skipping market cap filter")

        # Sort by dollar volume and take top N
        logger.info(f"\n5. Selecting top {top_n} by average dollar volume...")
        sorted_df = filtered_df.sort("avg_dollar_volume", descending=True)
        top_stocks = sorted_df.head(top_n)

        selected_symbols = top_stocks["symbol"].to_list()

        # Log statistics
        logger.info(f"\n{'='*80}")
        logger.info(f"SELECTION COMPLETE: {len(selected_symbols)} stocks selected")
        logger.info(f"{'='*80}")

        if len(top_stocks) > 0:
            logger.info(f"\nLiquidity Statistics:")
            logger.info(f"   Avg Dollar Volume Range:")
            logger.info(f"      Highest: ₹{top_stocks['avg_dollar_volume'].max():,.0f}")
            logger.info(f"      Lowest:  ₹{top_stocks['avg_dollar_volume'].min():,.0f}")
            logger.info(f"      Median:  ₹{top_stocks['avg_dollar_volume'].median():,.0f}")

            logger.info(f"\n   Top 10 Most Liquid:")
            for i, row in enumerate(top_stocks.head(10).iter_rows(named=True), 1):
                logger.info(
                    f"      {i:2d}. {row['symbol']:15s} "
                    f"₹{row['avg_dollar_volume']:>12,.0f} "
                    f"({row['avg_volume']:>10,.0f} shares/day)"
                )

        return selected_symbols

    def validate_liquidity_tier(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        min_trading_days: int = 40
    ) -> Tuple[List[str], List[str]]:
        """
        Validate that selected stocks meet minimum liquidity thresholds.

        Args:
            symbols: List of symbols to validate
            start_date: Start date for validation period
            end_date: End date for validation period
            min_trading_days: Minimum number of trading days required (default: 40)

        Returns:
            Tuple of (valid_symbols, invalid_symbols)
        """
        logger.info(f"\nValidating liquidity for {len(symbols)} symbols...")

        liquidity_df = self.calculate_average_dollar_volume(symbols, start_date, end_date)

        if liquidity_df.is_empty():
            return [], symbols

        # Check trading days
        valid_df = liquidity_df.filter(pl.col("trading_days") >= min_trading_days)
        invalid_df = liquidity_df.filter(pl.col("trading_days") < min_trading_days)

        valid_symbols = valid_df["symbol"].to_list()
        invalid_symbols = invalid_df["symbol"].to_list()

        if invalid_symbols:
            logger.warning(f"   ⚠️  {len(invalid_symbols)} symbols have insufficient trading days:")
            for symbol in invalid_symbols:
                days = liquidity_df.filter(pl.col("symbol") == symbol)["trading_days"][0]
                logger.warning(f"      {symbol}: {days} days (need {min_trading_days})")

        logger.info(f"   ✅ {len(valid_symbols)} symbols passed validation")

        return valid_symbols, invalid_symbols


# Convenience function
def get_nifty500_liquid_stocks(top_n: int = 250, lookback_days: int = 60) -> List[str]:
    """
    Convenience function to get top N liquid stocks from Nifty 500.

    Args:
        top_n: Number of stocks to return (default: 250)
        lookback_days: Lookback period for liquidity calculation (default: 60)

    Returns:
        List of symbols sorted by liquidity
    """
    filter = LiquidityFilter(lookback_days=lookback_days)
    return filter.get_liquid_stocks(
        index_name='NIFTY 500',
        top_n=top_n,
        min_volume=100_000,
        min_market_cap=1000
    )


if __name__ == "__main__":
    """Test liquidity filter with Nifty 500."""
    from lib.database import init_database, close_database

    init_database()

    try:
        # Test with top 10 for quick validation
        logger.info("Testing liquidity filter with top 10 stocks...")
        symbols = get_nifty500_liquid_stocks(top_n=10, lookback_days=60)

        logger.info(f"\n✅ Success! Selected {len(symbols)} stocks:")
        for i, symbol in enumerate(symbols, 1):
            logger.info(f"   {i}. {symbol}")

    except Exception as e:
        logger.error(f"Test failed: {e}", exc_info=True)

    finally:
        close_database()
