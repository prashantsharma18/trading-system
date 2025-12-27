"""
News sentiment features for trading strategies.

Aggregates news sentiment scores to create trading signals.
"""

import logging
from typing import Optional
from datetime import datetime, timedelta

import polars as pl

from lib.database import db, text

logger = logging.getLogger(__name__)


class SentimentFeatures:
    """
    Calculate features from news sentiment.

    These features provide insights into:
    - Recent news sentiment (last 7 days)
    - Sentiment momentum (improving vs deteriorating)
    - News volume (coverage intensity)
    """

    @staticmethod
    def load_sentiment_data(symbols: Optional[list[str]] = None,
                           start_date: Optional[datetime] = None,
                           end_date: Optional[datetime] = None) -> pl.DataFrame:
        """
        Load news sentiment data from database.

        Args:
            symbols: List of symbols
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with sentiment data
        """
        try:
            with db.get_session() as session:
                query_str = """
                    SELECT
                        symbol,
                        date,
                        headline,
                        sentiment_score,
                        source
                    FROM market_data.news_sentiment
                    WHERE 1=1
                """

                params = {}

                if symbols:
                    query_str += " AND symbol = ANY(:symbols)"
                    params["symbols"] = symbols

                if start_date:
                    query_str += " AND date >= :start_date"
                    params["start_date"] = start_date

                if end_date:
                    query_str += " AND date <= :end_date"
                    params["end_date"] = end_date

                query_str += " ORDER BY symbol, date DESC"

                query = text(query_str)
                result = session.execute(query, params)
                rows = result.fetchall()

                if not rows:
                    logger.warning("No sentiment data found")
                    return pl.DataFrame()

                df = pl.DataFrame({
                    "symbol": [row[0] for row in rows],
                    "date": [row[1] for row in rows],
                    "headline": [row[2] for row in rows],
                    "sentiment_score": [float(row[3]) for row in rows],
                    "source": [row[4] for row in rows],
                })

                logger.info(f"Loaded {len(df)} sentiment records")
                return df

        except Exception as e:
            logger.error(f"Error loading sentiment data: {e}")
            return pl.DataFrame()

    @staticmethod
    def aggregate_sentiment(df: pl.DataFrame, lookback_days: int = 7) -> pl.DataFrame:
        """
        Aggregate sentiment data to stock-level features.

        Args:
            df: DataFrame with sentiment data
            lookback_days: Number of days to aggregate

        Returns:
            DataFrame with aggregated sentiment features per symbol
        """
        if df.is_empty():
            return pl.DataFrame()

        # Filter to recent data
        cutoff_date = datetime.now() - timedelta(days=lookback_days)
        df = df.filter(pl.col("date") >= cutoff_date)

        # Aggregate by symbol
        sentiment_agg = df.group_by("symbol").agg([
            pl.col("sentiment_score").mean().alias("sentiment_avg"),
            pl.col("sentiment_score").std().alias("sentiment_volatility"),
            pl.col("sentiment_score").count().alias("news_volume"),
            pl.col("sentiment_score").filter(pl.col("sentiment_score") > 0.1).count().alias("positive_news_count"),
            pl.col("sentiment_score").filter(pl.col("sentiment_score") < -0.1).count().alias("negative_news_count"),
        ])

        # Calculate sentiment momentum (last 3 days vs previous 4 days)
        recent_sentiment = df.filter(
            pl.col("date") >= (datetime.now() - timedelta(days=3))
        ).group_by("symbol").agg([
            pl.col("sentiment_score").mean().alias("sentiment_recent_3d")
        ])

        older_sentiment = df.filter(
            (pl.col("date") < (datetime.now() - timedelta(days=3))) &
            (pl.col("date") >= (datetime.now() - timedelta(days=7)))
        ).group_by("symbol").agg([
            pl.col("sentiment_score").mean().alias("sentiment_older_4d")
        ])

        # Merge
        sentiment_agg = sentiment_agg.join(recent_sentiment, on="symbol", how="left")
        sentiment_agg = sentiment_agg.join(older_sentiment, on="symbol", how="left")

        # Calculate momentum (change in sentiment)
        sentiment_agg = sentiment_agg.with_columns([
            (
                pl.col("sentiment_recent_3d").fill_null(0) -
                pl.col("sentiment_older_4d").fill_null(0)
            ).alias("sentiment_momentum")
        ])

        # Positive/negative ratio
        sentiment_agg = sentiment_agg.with_columns([
            pl.when(
                (pl.col("positive_news_count") + pl.col("negative_news_count")) == 0
            )
            .then(0.5)
            .otherwise(
                pl.col("positive_news_count") /
                (pl.col("positive_news_count") + pl.col("negative_news_count"))
            )
            .alias("sentiment_positive_ratio")
        ])

        logger.info(f"Aggregated sentiment for {len(sentiment_agg)} stocks")

        return sentiment_agg

    @staticmethod
    def merge_with_stock_data(stock_df: pl.DataFrame,
                              sentiment_df: pl.DataFrame) -> pl.DataFrame:
        """
        Merge sentiment features with stock data.

        Args:
            stock_df: Stock OHLCV data
            sentiment_df: Aggregated sentiment data

        Returns:
            Merged DataFrame
        """
        if "symbol" not in stock_df.columns or "symbol" not in sentiment_df.columns:
            logger.error("Both DataFrames must have 'symbol' column")
            return stock_df

        # Select relevant features
        sentiment_features = sentiment_df.select([
            "symbol",
            "sentiment_avg",
            "sentiment_momentum",
            "sentiment_positive_ratio",
            "news_volume"
        ])

        # Left join
        merged = stock_df.join(sentiment_features, on="symbol", how="left")

        # Fill nulls (stocks with no news coverage)
        merged = merged.with_columns([
            pl.col("sentiment_avg").fill_null(0.0),
            pl.col("sentiment_momentum").fill_null(0.0),
            pl.col("sentiment_positive_ratio").fill_null(0.5),  # Neutral
            pl.col("news_volume").fill_null(0),
        ])

        logger.info(f"Merged stock data with sentiment features: {len(merged)} rows")

        return merged
