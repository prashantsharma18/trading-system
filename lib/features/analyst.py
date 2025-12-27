"""
Analyst features for trading strategies.

Incorporates analyst recommendations, target prices, and estimates
to gauge market sentiment and expectations.
"""

import logging
from typing import Optional
from datetime import datetime

import polars as pl

from lib.database import db, text

logger = logging.getLogger(__name__)


class AnalystFeatures:
    """
    Calculate features from analyst data.

    These features provide insights into:
    - Analyst sentiment (buy/hold/sell ratio)
    - Price expectations (target vs current)
    - Earnings expectations
    - Recent rating changes (momentum)
    """

    @staticmethod
    def load_analyst_data(symbols: Optional[list[str]] = None,
                         as_of_date: Optional[datetime] = None) -> pl.DataFrame:
        """
        Load analyst data from database.

        Args:
            symbols: List of symbols to load
            as_of_date: Get data as of this date

        Returns:
            DataFrame with analyst data
        """
        try:
            with db.get_session() as session:
                query_str = """
                    SELECT DISTINCT ON (symbol)
                        symbol,
                        as_of_date,
                        buy_count,
                        hold_count,
                        sell_count,
                        target_price_avg,
                        target_price_high,
                        target_price_low,
                        eps_estimate_current_year,
                        eps_estimate_next_year,
                        revenue_estimate_current_year,
                        upgrades_last_month,
                        downgrades_last_month
                    FROM market_data.analyst_data
                    WHERE 1=1
                """

                params = {}

                if symbols:
                    query_str += " AND symbol = ANY(:symbols)"
                    params["symbols"] = symbols

                if as_of_date:
                    query_str += " AND as_of_date <= :as_of_date"
                    params["as_of_date"] = as_of_date

                query_str += " ORDER BY symbol, as_of_date DESC"

                query = text(query_str)
                result = session.execute(query, params)
                rows = result.fetchall()

                if not rows:
                    logger.warning("No analyst data found")
                    return pl.DataFrame()

                df = pl.DataFrame({
                    "symbol": [row[0] for row in rows],
                    "analyst_as_of_date": [row[1] for row in rows],
                    "buy_count": [int(row[2]) if row[2] is not None else None for row in rows],
                    "hold_count": [int(row[3]) if row[3] is not None else None for row in rows],
                    "sell_count": [int(row[4]) if row[4] is not None else None for row in rows],
                    "target_price_avg": [float(row[5]) if row[5] is not None else None for row in rows],
                    "target_price_high": [float(row[6]) if row[6] is not None else None for row in rows],
                    "target_price_low": [float(row[7]) if row[7] is not None else None for row in rows],
                    "eps_estimate_current_year": [float(row[8]) if row[8] is not None else None for row in rows],
                    "eps_estimate_next_year": [float(row[9]) if row[9] is not None else None for row in rows],
                    "revenue_estimate_current_year": [float(row[10]) if row[10] is not None else None for row in rows],
                    "upgrades_last_month": [int(row[11]) if row[11] is not None else None for row in rows],
                    "downgrades_last_month": [int(row[12]) if row[12] is not None else None for row in rows],
                })

                logger.info(f"Loaded analyst data for {len(df)} stocks")
                return df

        except Exception as e:
            logger.error(f"Error loading analyst data: {e}")
            return pl.DataFrame()

    @staticmethod
    def calculate_analyst_features(df: pl.DataFrame, current_prices: pl.DataFrame) -> pl.DataFrame:
        """
        Calculate derived analyst features.

        Args:
            df: DataFrame with analyst data
            current_prices: DataFrame with symbol and current price

        Returns:
            DataFrame with analyst features
        """
        # Calculate total analyst coverage
        df = df.with_columns([
            (
                pl.col("buy_count").fill_null(0) +
                pl.col("hold_count").fill_null(0) +
                pl.col("sell_count").fill_null(0)
            ).alias("total_analysts")
        ])

        # Analyst sentiment score (-1 to +1)
        df = df.with_columns([
            pl.when(pl.col("total_analysts") == 0)
            .then(0.0)
            .otherwise(
                (
                    pl.col("buy_count").fill_null(0) -
                    pl.col("sell_count").fill_null(0)
                ) / pl.col("total_analysts")
            )
            .alias("analyst_sentiment")
        ])

        # Buy ratio (0 to 1)
        df = df.with_columns([
            pl.when(pl.col("total_analysts") == 0)
            .then(0.5)  # Neutral if no coverage
            .otherwise(
                pl.col("buy_count").fill_null(0) / pl.col("total_analysts")
            )
            .alias("buy_ratio")
        ])

        # Merge with current prices to calculate upside
        df = df.join(current_prices, on="symbol", how="left")

        # Target price upside (%)
        df = df.with_columns([
            pl.when(
                pl.col("target_price_avg").is_null() |
                pl.col("close").is_null() |
                (pl.col("close") == 0)
            )
            .then(None)
            .otherwise(
                (pl.col("target_price_avg") - pl.col("close")) / pl.col("close")
            )
            .alias("target_upside")
        ])

        # Recent momentum (upgrades - downgrades)
        df = df.with_columns([
            (
                pl.col("upgrades_last_month").fill_null(0) -
                pl.col("downgrades_last_month").fill_null(0)
            ).alias("rating_momentum")
        ])

        return df

    @staticmethod
    def merge_with_stock_data(stock_df: pl.DataFrame,
                              analyst_df: pl.DataFrame) -> pl.DataFrame:
        """
        Merge analyst features with stock data.

        Args:
            stock_df: Stock OHLCV data
            analyst_df: Analyst data

        Returns:
            Merged DataFrame
        """
        if "symbol" not in stock_df.columns or "symbol" not in analyst_df.columns:
            logger.error("Both DataFrames must have 'symbol' column")
            return stock_df

        # Select only analyst features (exclude redundant close price)
        analyst_features = analyst_df.select([
            "symbol",
            "analyst_sentiment",
            "buy_ratio",
            "target_upside",
            "rating_momentum",
            "total_analysts"
        ])

        # Left join
        merged = stock_df.join(analyst_features, on="symbol", how="left")

        logger.info(f"Merged stock data with analyst features: {len(merged)} rows")

        return merged
