"""
Cross-asset features for trading strategies.

Incorporates signals from USD/INR, Gold, Crude Oil, global indices, and VIX
to provide market context and sentiment indicators.
"""

import logging
from typing import Optional
from datetime import datetime

import polars as pl
import numpy as np

from lib.database import db, text

logger = logging.getLogger(__name__)


class CrossAssetFeatures:
    """
    Calculate cross-asset features from global market data.

    These features provide context about:
    - Currency movements (USD/INR)
    - Commodity trends (Gold, Crude)
    - Global market sentiment (SPX, NIFTY50)
    - Volatility regime (VIX)
    """

    @staticmethod
    def load_cross_asset_data(start_date: datetime, end_date: datetime) -> pl.DataFrame:
        """
        Load cross-asset data from database.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with cross-asset prices
        """
        try:
            with db.get_session() as session:
                query = text("""
                    SELECT time, asset, price
                    FROM market_data.cross_asset
                    WHERE time >= :start_date
                      AND time <= :end_date
                    ORDER BY asset, time
                """)

                result = session.execute(
                    query,
                    {"start_date": start_date, "end_date": end_date}
                )
                rows = result.fetchall()

                if not rows:
                    logger.warning(f"No cross-asset data found for {start_date} to {end_date}")
                    return pl.DataFrame()

                df = pl.DataFrame({
                    "time": [row[0] for row in rows],
                    "asset": [row[1] for row in rows],
                    "price": [float(row[2]) for row in rows],
                })

                logger.info(f"Loaded {len(df)} cross-asset rows")
                return df

        except Exception as e:
            logger.error(f"Error loading cross-asset data: {e}")
            return pl.DataFrame()

    @staticmethod
    def calculate_asset_returns(df: pl.DataFrame, periods: list[int] = [1, 5, 20]) -> pl.DataFrame:
        """
        Calculate returns for each asset over multiple periods.

        Args:
            df: DataFrame with time, asset, price columns
            periods: List of lookback periods

        Returns:
            DataFrame with return columns
        """
        # Process each asset separately
        assets = df["asset"].unique().to_list()

        dfs = []
        for asset in assets:
            asset_df = df.filter(pl.col("asset") == asset).sort("time")

            # Calculate returns for each period
            for period in periods:
                asset_df = asset_df.with_columns([
                    (pl.col("price") / pl.col("price").shift(period) - 1.0)
                    .alias(f"return_{period}d")
                ])

            dfs.append(asset_df)

        # Combine all assets
        return pl.concat(dfs)

    @staticmethod
    def pivot_asset_features(df: pl.DataFrame) -> pl.DataFrame:
        """
        Pivot cross-asset data so each asset becomes columns.

        Converts:
            time, asset, price, return_1d, return_20d
        To:
            time, usdinr_price, usdinr_return_1d, gold_price, gold_return_1d, ...

        Args:
            df: DataFrame with asset features

        Returns:
            Wide-format DataFrame with one row per date
        """
        # Get all unique dates across all assets
        all_dates = df.select("time").unique().sort("time")

        # Get list of assets
        assets = df["asset"].unique().to_list()

        # Get list of feature columns (excluding time and asset)
        feature_cols = [col for col in df.columns if col not in ["time", "asset"]]

        # Start with the date column
        result_df = all_dates

        # For each asset, join its features
        for asset in assets:
            asset_df = df.filter(pl.col("asset") == asset).select(["time"] + feature_cols)

            # Rename columns to include asset prefix
            rename_map = {col: f"{asset.lower()}_{col}" for col in feature_cols}
            asset_df = asset_df.rename(rename_map)

            # Left join to preserve all dates
            result_df = result_df.join(asset_df, on="time", how="left")

        return result_df

    @staticmethod
    def calculate_momentum_indicators(df: pl.DataFrame) -> pl.DataFrame:
        """
        Calculate momentum indicators for cross-asset data.

        Args:
            df: Pivoted DataFrame with asset features as columns

        Returns:
            DataFrame with momentum indicators
        """
        # USD/INR momentum (currency strength)
        if "usdinr_return_20d" in df.columns:
            df = df.with_columns([
                pl.col("usdinr_return_20d").alias("currency_momentum")
            ])

        # Gold momentum (risk-off indicator)
        # Rising gold often means risk-off sentiment
        if "gold_return_20d" in df.columns:
            df = df.with_columns([
                pl.col("gold_return_20d").alias("risk_off_indicator")
            ])

        # Crude oil momentum (energy sector signal)
        if "crude_return_20d" in df.columns:
            df = df.with_columns([
                pl.col("crude_return_20d").alias("energy_momentum")
            ])

        # Global market sentiment (SPX)
        if "spx_return_20d" in df.columns:
            df = df.with_columns([
                pl.col("spx_return_20d").alias("global_sentiment")
            ])

        # Local market momentum (NIFTY50)
        if "nifty50_return_20d" in df.columns:
            df = df.with_columns([
                pl.col("nifty50_return_20d").alias("market_momentum")
            ])

        # VIX level (volatility regime)
        if "vix_price" in df.columns:
            df = df.with_columns([
                pl.col("vix_price").alias("volatility_level")
            ])

            # VIX change (volatility trend)
            if "vix_return_20d" in df.columns:
                df = df.with_columns([
                    pl.col("vix_return_20d").alias("volatility_trend")
                ])

        return df

    @staticmethod
    def calculate_correlations(stock_returns: pl.DataFrame,
                               cross_asset_df: pl.DataFrame,
                               window: int = 60) -> pl.DataFrame:
        """
        Calculate rolling correlations between stock returns and cross-asset returns.

        This helps identify regime-dependent relationships.

        Args:
            stock_returns: DataFrame with stock returns
            cross_asset_df: Pivoted cross-asset DataFrame
            window: Rolling window for correlation

        Returns:
            DataFrame with correlation features
        """
        # This would calculate correlations but requires aligning dates
        # For now, we'll return the input as correlations are complex
        # and better done during model training
        logger.info("Correlation calculation not yet implemented")
        return stock_returns

    @staticmethod
    def merge_with_stock_data(stock_df: pl.DataFrame,
                              cross_asset_df: pl.DataFrame) -> pl.DataFrame:
        """
        Merge cross-asset features with stock data.

        Args:
            stock_df: Stock OHLCV data with features
            cross_asset_df: Pivoted cross-asset features

        Returns:
            Merged DataFrame with both stock and cross-asset features
        """
        # Ensure both have time column
        if "time" not in stock_df.columns or "time" not in cross_asset_df.columns:
            logger.error("Both DataFrames must have 'time' column")
            return stock_df

        # Left join to keep all stock data
        merged = stock_df.join(cross_asset_df, on="time", how="left")

        logger.info(f"Merged stock data with cross-asset features: {len(merged)} rows")

        return merged

    @staticmethod
    def calculate_all_features(start_date: datetime,
                               end_date: datetime) -> pl.DataFrame:
        """
        Calculate all cross-asset features.

        This is the main entry point for cross-asset feature generation.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Wide-format DataFrame with cross-asset features
        """
        logger.info(f"Calculating cross-asset features from {start_date} to {end_date}")

        # Load cross-asset data
        df = CrossAssetFeatures.load_cross_asset_data(start_date, end_date)

        if df.is_empty():
            logger.warning("No cross-asset data available")
            return pl.DataFrame()

        # Calculate returns
        df = CrossAssetFeatures.calculate_asset_returns(df, periods=[1, 5, 20])

        # Pivot to wide format
        df_wide = CrossAssetFeatures.pivot_asset_features(df)

        # Forward-fill missing values (when markets are closed on different days)
        # This ensures we use the last known value when a market is closed
        df_wide = df_wide.fill_null(strategy="forward")

        # Calculate momentum indicators
        df_wide = CrossAssetFeatures.calculate_momentum_indicators(df_wide)

        logger.info(f"Generated {len(df_wide.columns)} cross-asset feature columns")

        return df_wide

    @staticmethod
    def get_market_regime(df: pl.DataFrame) -> pl.DataFrame:
        """
        Classify market regime based on cross-asset signals.

        Simple rule-based regime classification:
        - Bull: SPX up, VIX low
        - Bear: SPX down, VIX high
        - High Vol: VIX > 25
        - Low Vol: VIX < 15

        Args:
            df: DataFrame with cross-asset features

        Returns:
            DataFrame with regime classification
        """
        # Default regime scores
        df = df.with_columns([
            pl.lit(0.0).alias("regime_bull"),
            pl.lit(0.0).alias("regime_bear"),
            pl.lit(0.0).alias("regime_high_vol"),
            pl.lit(0.0).alias("regime_low_vol")
        ])

        # Bull regime: positive market momentum, low volatility
        if "global_sentiment" in df.columns and "volatility_level" in df.columns:
            df = df.with_columns([
                pl.when(
                    (pl.col("global_sentiment") > 0.0) &
                    (pl.col("volatility_level") < 20.0)
                )
                .then(1.0)
                .otherwise(pl.col("regime_bull"))
                .alias("regime_bull")
            ])

        # Bear regime: negative market momentum, high volatility
        if "global_sentiment" in df.columns and "volatility_level" in df.columns:
            df = df.with_columns([
                pl.when(
                    (pl.col("global_sentiment") < 0.0) &
                    (pl.col("volatility_level") > 25.0)
                )
                .then(1.0)
                .otherwise(pl.col("regime_bear"))
                .alias("regime_bear")
            ])

        # High volatility regime
        if "volatility_level" in df.columns:
            df = df.with_columns([
                pl.when(pl.col("volatility_level") > 25.0)
                .then(1.0)
                .otherwise(0.0)
                .alias("regime_high_vol")
            ])

        # Low volatility regime
        if "volatility_level" in df.columns:
            df = df.with_columns([
                pl.when(pl.col("volatility_level") < 15.0)
                .then(1.0)
                .otherwise(0.0)
                .alias("regime_low_vol")
            ])

        return df
