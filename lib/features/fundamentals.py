"""
Fundamental features for trading strategies.

Incorporates valuation, profitability, growth, and quality metrics
from company financials.
"""

import logging
from typing import Optional
from datetime import datetime

import polars as pl

from lib.database import db, text

logger = logging.getLogger(__name__)


class FundamentalFeatures:
    """
    Calculate fundamental features from financial data.

    These features provide insights into:
    - Valuation (P/E, P/B, etc.)
    - Profitability (ROE, ROCE, margins)
    - Growth (sales growth, profit growth)
    - Quality (debt levels, liquidity)
    """

    @staticmethod
    def load_fundamentals(symbols: Optional[list[str]] = None,
                         as_of_date: Optional[datetime] = None) -> pl.DataFrame:
        """
        Load fundamental data from database.

        Args:
            symbols: List of symbols to load (if None, loads all)
            as_of_date: Get data as of this date (if None, gets latest)

        Returns:
            DataFrame with fundamental data
        """
        try:
            with db.get_session() as session:
                query_str = """
                    SELECT DISTINCT ON (symbol)
                        symbol,
                        as_of_date,
                        market_cap,
                        pe_ratio,
                        pb_ratio,
                        ev_ebitda,
                        div_yield,
                        roe,
                        roa,
                        roce,
                        npm,
                        sales_growth,
                        profit_growth,
                        debt_to_equity,
                        current_ratio,
                        interest_coverage
                    FROM market_data.fundamentals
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
                    logger.warning(f"No fundamental data found")
                    return pl.DataFrame()

                df = pl.DataFrame({
                    "symbol": [row[0] for row in rows],
                    "as_of_date": [row[1] for row in rows],
                    "market_cap": [float(row[2]) if row[2] is not None else None for row in rows],
                    "pe_ratio": [float(row[3]) if row[3] is not None else None for row in rows],
                    "pb_ratio": [float(row[4]) if row[4] is not None else None for row in rows],
                    "ev_ebitda": [float(row[5]) if row[5] is not None else None for row in rows],
                    "div_yield": [float(row[6]) if row[6] is not None else None for row in rows],
                    "roe": [float(row[7]) if row[7] is not None else None for row in rows],
                    "roa": [float(row[8]) if row[8] is not None else None for row in rows],
                    "roce": [float(row[9]) if row[9] is not None else None for row in rows],
                    "npm": [float(row[10]) if row[10] is not None else None for row in rows],
                    "sales_growth": [float(row[11]) if row[11] is not None else None for row in rows],
                    "profit_growth": [float(row[12]) if row[12] is not None else None for row in rows],
                    "debt_to_equity": [float(row[13]) if row[13] is not None else None for row in rows],
                    "current_ratio": [float(row[14]) if row[14] is not None else None for row in rows],
                    "interest_coverage": [float(row[15]) if row[15] is not None else None for row in rows],
                })

                logger.info(f"Loaded fundamentals for {len(df)} stocks")
                return df

        except Exception as e:
            logger.error(f"Error loading fundamentals: {e}")
            return pl.DataFrame()

    @staticmethod
    def calculate_composite_scores(df: pl.DataFrame) -> pl.DataFrame:
        """
        Calculate composite quality/value scores.

        Args:
            df: DataFrame with fundamental metrics

        Returns:
            DataFrame with composite scores added
        """
        # Value score (lower is better for ratios, higher for yield)
        # Normalize to 0-1 scale
        df = df.with_columns([
            # PE < 15 is good, > 30 is expensive
            pl.when(pl.col("pe_ratio").is_null())
            .then(0.5)
            .when(pl.col("pe_ratio") < 15)
            .then(1.0)
            .when(pl.col("pe_ratio") > 30)
            .then(0.0)
            .otherwise(1.0 - (pl.col("pe_ratio") - 15) / 15)
            .alias("pe_score"),

            # PB < 3 is good, > 6 is expensive
            pl.when(pl.col("pb_ratio").is_null())
            .then(0.5)
            .when(pl.col("pb_ratio") < 3)
            .then(1.0)
            .when(pl.col("pb_ratio") > 6)
            .then(0.0)
            .otherwise(1.0 - (pl.col("pb_ratio") - 3) / 3)
            .alias("pb_score"),
        ])

        # Quality score (higher ROE, lower debt is better)
        df = df.with_columns([
            # ROE > 15% is good
            pl.when(pl.col("roe").is_null())
            .then(0.5)
            .when(pl.col("roe") > 0.20)
            .then(1.0)
            .when(pl.col("roe") < 0.10)
            .then(0.0)
            .otherwise((pl.col("roe") - 0.10) / 0.10)
            .alias("roe_score"),

            # D/E < 0.5 is good, > 2 is risky
            pl.when(pl.col("debt_to_equity").is_null())
            .then(0.5)
            .when(pl.col("debt_to_equity") < 0.5)
            .then(1.0)
            .when(pl.col("debt_to_equity") > 2.0)
            .then(0.0)
            .otherwise(1.0 - (pl.col("debt_to_equity") - 0.5) / 1.5)
            .alias("debt_score"),
        ])

        # Composite scores
        df = df.with_columns([
            ((pl.col("pe_score") + pl.col("pb_score")) / 2.0).alias("value_score"),
            ((pl.col("roe_score") + pl.col("debt_score")) / 2.0).alias("quality_score"),
        ])

        # Growth momentum (positive growth is good)
        df = df.with_columns([
            pl.when(pl.col("profit_growth").is_null())
            .then(0.0)
            .when(pl.col("profit_growth") > 0.20)
            .then(1.0)
            .when(pl.col("profit_growth") < -0.10)
            .then(-1.0)
            .otherwise(pl.col("profit_growth"))
            .alias("growth_score"),
        ])

        return df

    @staticmethod
    def merge_with_stock_data(stock_df: pl.DataFrame,
                              fundamentals_df: pl.DataFrame) -> pl.DataFrame:
        """
        Merge fundamental features with stock data.

        Args:
            stock_df: Stock OHLCV data with features
            fundamentals_df: Fundamental data

        Returns:
            Merged DataFrame
        """
        if "symbol" not in stock_df.columns or "symbol" not in fundamentals_df.columns:
            logger.error("Both DataFrames must have 'symbol' column")
            return stock_df

        # Left join to keep all stock data
        merged = stock_df.join(fundamentals_df, on="symbol", how="left")

        logger.info(f"Merged stock data with fundamentals: {len(merged)} rows")

        return merged
