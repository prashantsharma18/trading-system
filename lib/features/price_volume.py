"""
Technical indicators based on price and volume.

All features are point-in-time correct - they use only historical data
available at the time of calculation.
"""

import logging
from typing import Optional

import polars as pl
import numpy as np

logger = logging.getLogger(__name__)


class TechnicalFeatures:
    """
    Calculate technical indicators from OHLCV data.

    All methods ensure point-in-time correctness by using only
    data available up to (and including) the current row.
    """

    @staticmethod
    def calculate_returns(df: pl.DataFrame, periods: list[int] = [1, 5, 20, 60, 126, 252]) -> pl.DataFrame:
        """
        Calculate returns over multiple periods.

        Args:
            df: DataFrame with 'close' column, sorted by time
            periods: List of lookback periods in days

        Returns:
            DataFrame with return columns added
        """
        for period in periods:
            df = df.with_columns([
                (pl.col("close") / pl.col("close").shift(period) - 1.0)
                .alias(f"return_{period}d")
            ])

        return df

    @staticmethod
    def calculate_volatility(df: pl.DataFrame, windows: list[int] = [20, 60]) -> pl.DataFrame:
        """
        Calculate rolling volatility (standard deviation of returns).

        Args:
            df: DataFrame with 'return_1d' column
            windows: List of rolling window sizes

        Returns:
            DataFrame with volatility columns added
        """
        # Ensure return_1d exists
        if "return_1d" not in df.columns:
            df = TechnicalFeatures.calculate_returns(df, periods=[1])

        for window in windows:
            df = df.with_columns([
                pl.col("return_1d").rolling_std(window_size=window)
                .alias(f"volatility_{window}d")
            ])

        return df

    @staticmethod
    def calculate_moving_averages(df: pl.DataFrame, windows: list[int] = [20, 50, 200]) -> pl.DataFrame:
        """
        Calculate simple moving averages of close price.

        Args:
            df: DataFrame with 'close' column
            windows: List of MA window sizes

        Returns:
            DataFrame with SMA columns and price ratios
        """
        for window in windows:
            # Simple moving average
            df = df.with_columns([
                pl.col("close").rolling_mean(window_size=window)
                .alias(f"sma_{window}")
            ])

            # Price ratio to SMA (momentum indicator)
            df = df.with_columns([
                (pl.col("close") / pl.col(f"sma_{window}") - 1.0)
                .alias(f"price_to_sma_{window}")
            ])

        return df

    @staticmethod
    def calculate_bollinger_bands(df: pl.DataFrame, window: int = 20, num_std: float = 2.0) -> pl.DataFrame:
        """
        Calculate Bollinger Bands and position within bands.

        Args:
            df: DataFrame with 'close' column
            window: Window size for SMA and std
            num_std: Number of standard deviations for bands

        Returns:
            DataFrame with Bollinger Band features
        """
        # Middle band (SMA)
        df = df.with_columns([
            pl.col("close").rolling_mean(window_size=window)
            .alias("bb_middle")
        ])

        # Standard deviation
        df = df.with_columns([
            pl.col("close").rolling_std(window_size=window)
            .alias("bb_std")
        ])

        # Upper and lower bands
        df = df.with_columns([
            (pl.col("bb_middle") + num_std * pl.col("bb_std")).alias("bb_upper"),
            (pl.col("bb_middle") - num_std * pl.col("bb_std")).alias("bb_lower")
        ])

        # Band width (volatility indicator)
        df = df.with_columns([
            ((pl.col("bb_upper") - pl.col("bb_lower")) / pl.col("bb_middle"))
            .alias("bb_width")
        ])

        # %B: Position within bands (0 = lower band, 1 = upper band)
        df = df.with_columns([
            ((pl.col("close") - pl.col("bb_lower")) / (pl.col("bb_upper") - pl.col("bb_lower")))
            .alias("bb_position")
        ])

        # Clean up intermediate columns
        df = df.drop(["bb_std"])

        return df

    @staticmethod
    def calculate_rsi(df: pl.DataFrame, period: int = 14) -> pl.DataFrame:
        """
        Calculate Relative Strength Index (RSI).

        RSI = 100 - (100 / (1 + RS))
        where RS = Average Gain / Average Loss

        Args:
            df: DataFrame with 'close' column
            period: RSI period (typically 14)

        Returns:
            DataFrame with RSI column
        """
        # Calculate price changes
        df = df.with_columns([
            (pl.col("close") - pl.col("close").shift(1)).alias("price_change")
        ])

        # Separate gains and losses
        df = df.with_columns([
            pl.when(pl.col("price_change") > 0)
              .then(pl.col("price_change"))
              .otherwise(0.0)
              .alias("gain"),
            pl.when(pl.col("price_change") < 0)
              .then(-pl.col("price_change"))
              .otherwise(0.0)
              .alias("loss")
        ])

        # Calculate average gain and loss using EMA
        df = df.with_columns([
            pl.col("gain").ewm_mean(span=period, adjust=False).alias("avg_gain"),
            pl.col("loss").ewm_mean(span=period, adjust=False).alias("avg_loss")
        ])

        # Calculate RS and RSI
        df = df.with_columns([
            (pl.col("avg_gain") / pl.col("avg_loss")).alias("rs")
        ])

        df = df.with_columns([
            (100.0 - (100.0 / (1.0 + pl.col("rs")))).alias(f"rsi_{period}")
        ])

        # Clean up intermediate columns
        df = df.drop(["price_change", "gain", "loss", "avg_gain", "avg_loss", "rs"])

        return df

    @staticmethod
    def calculate_macd(df: pl.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pl.DataFrame:
        """
        Calculate MACD (Moving Average Convergence Divergence).

        MACD = EMA(fast) - EMA(slow)
        Signal = EMA(MACD, signal_period)
        Histogram = MACD - Signal

        Args:
            df: DataFrame with 'close' column
            fast: Fast EMA period
            slow: Slow EMA period
            signal: Signal line EMA period

        Returns:
            DataFrame with MACD features
        """
        # Calculate EMAs
        df = df.with_columns([
            pl.col("close").ewm_mean(span=fast, adjust=False).alias("ema_fast"),
            pl.col("close").ewm_mean(span=slow, adjust=False).alias("ema_slow")
        ])

        # MACD line
        df = df.with_columns([
            (pl.col("ema_fast") - pl.col("ema_slow")).alias("macd")
        ])

        # Signal line
        df = df.with_columns([
            pl.col("macd").ewm_mean(span=signal, adjust=False).alias("macd_signal")
        ])

        # Histogram
        df = df.with_columns([
            (pl.col("macd") - pl.col("macd_signal")).alias("macd_histogram")
        ])

        # Clean up intermediate columns
        df = df.drop(["ema_fast", "ema_slow"])

        return df

    @staticmethod
    def calculate_atr(df: pl.DataFrame, period: int = 14) -> pl.DataFrame:
        """
        Calculate Average True Range (ATR).

        True Range = max(high - low, abs(high - prev_close), abs(low - prev_close))
        ATR = EMA(True Range, period)

        Args:
            df: DataFrame with 'high', 'low', 'close' columns
            period: ATR period

        Returns:
            DataFrame with ATR column
        """
        # Calculate true range components
        df = df.with_columns([
            (pl.col("high") - pl.col("low")).alias("hl_range"),
            (pl.col("high") - pl.col("close").shift(1)).abs().alias("hc_range"),
            (pl.col("low") - pl.col("close").shift(1)).abs().alias("lc_range")
        ])

        # True range is the maximum of the three
        df = df.with_columns([
            pl.max_horizontal("hl_range", "hc_range", "lc_range").alias("true_range")
        ])

        # ATR is EMA of true range
        df = df.with_columns([
            pl.col("true_range").ewm_mean(span=period, adjust=False).alias(f"atr_{period}")
        ])

        # ATR as percentage of price
        df = df.with_columns([
            (pl.col(f"atr_{period}") / pl.col("close") * 100.0).alias(f"atr_{period}_pct")
        ])

        # Clean up intermediate columns
        df = df.drop(["hl_range", "hc_range", "lc_range", "true_range"])

        return df

    @staticmethod
    def calculate_adx(df: pl.DataFrame, period: int = 14) -> pl.DataFrame:
        """
        Calculate Average Directional Index (ADX).

        ADX measures trend strength (0-100):
        - 0-25: Weak/no trend
        - 25-50: Strong trend
        - 50-75: Very strong trend
        - 75-100: Extremely strong trend

        Args:
            df: DataFrame with 'high', 'low', 'close' columns
            period: ADX period

        Returns:
            DataFrame with ADX column
        """
        # Calculate directional movement
        df = df.with_columns([
            (pl.col("high") - pl.col("high").shift(1)).alias("up_move"),
            (pl.col("low").shift(1) - pl.col("low")).alias("down_move")
        ])

        # Positive and negative directional indicators
        df = df.with_columns([
            pl.when((pl.col("up_move") > pl.col("down_move")) & (pl.col("up_move") > 0))
              .then(pl.col("up_move"))
              .otherwise(0.0)
              .alias("plus_dm"),
            pl.when((pl.col("down_move") > pl.col("up_move")) & (pl.col("down_move") > 0))
              .then(pl.col("down_move"))
              .otherwise(0.0)
              .alias("minus_dm")
        ])

        # Calculate ATR if not already present
        if f"atr_{period}" not in df.columns:
            df = TechnicalFeatures.calculate_atr(df, period=period)

        # Smooth DM and calculate DI
        df = df.with_columns([
            pl.col("plus_dm").ewm_mean(span=period, adjust=False).alias("plus_di_raw"),
            pl.col("minus_dm").ewm_mean(span=period, adjust=False).alias("minus_di_raw")
        ])

        df = df.with_columns([
            (pl.col("plus_di_raw") / pl.col(f"atr_{period}") * 100.0).alias("plus_di"),
            (pl.col("minus_di_raw") / pl.col(f"atr_{period}") * 100.0).alias("minus_di")
        ])

        # Calculate DX
        df = df.with_columns([
            ((pl.col("plus_di") - pl.col("minus_di")).abs() /
             (pl.col("plus_di") + pl.col("minus_di")) * 100.0).alias("dx")
        ])

        # ADX is EMA of DX
        df = df.with_columns([
            pl.col("dx").ewm_mean(span=period, adjust=False).alias(f"adx_{period}")
        ])

        # Clean up intermediate columns
        df = df.drop(["up_move", "down_move", "plus_dm", "minus_dm",
                      "plus_di_raw", "minus_di_raw", "plus_di", "minus_di", "dx"])

        return df

    @staticmethod
    def calculate_volume_features(df: pl.DataFrame, windows: list[int] = [20, 60]) -> pl.DataFrame:
        """
        Calculate volume-based features.

        Args:
            df: DataFrame with 'volume' and 'close' columns
            windows: Rolling window sizes

        Returns:
            DataFrame with volume features
        """
        for window in windows:
            # Volume moving average
            df = df.with_columns([
                pl.col("volume").rolling_mean(window_size=window)
                .alias(f"volume_ma_{window}")
            ])

            # Volume ratio (current volume / average volume)
            df = df.with_columns([
                (pl.col("volume") / pl.col(f"volume_ma_{window}"))
                .alias(f"volume_ratio_{window}d")
            ])

        # Dollar volume (price × volume)
        df = df.with_columns([
            (pl.col("close") * pl.col("volume")).alias("dollar_volume")
        ])

        # On-Balance Volume (OBV)
        df = df.with_columns([
            pl.when(pl.col("close") > pl.col("close").shift(1))
              .then(pl.col("volume"))
              .when(pl.col("close") < pl.col("close").shift(1))
              .then(-pl.col("volume"))
              .otherwise(0)
              .alias("obv_flow")
        ])

        df = df.with_columns([
            pl.col("obv_flow").cum_sum().alias("obv")
        ])

        # Clean up intermediate column
        df = df.drop(["obv_flow"])

        return df

    @staticmethod
    def calculate_price_channels(df: pl.DataFrame, window: int = 252) -> pl.DataFrame:
        """
        Calculate price channels (52-week high/low).

        Args:
            df: DataFrame with 'high', 'low', 'close' columns
            window: Window size (252 days = 1 year)

        Returns:
            DataFrame with price channel features
        """
        # Rolling high and low
        df = df.with_columns([
            pl.col("high").rolling_max(window_size=window).alias(f"high_{window}d"),
            pl.col("low").rolling_min(window_size=window).alias(f"low_{window}d")
        ])

        # Distance from high/low as percentage
        df = df.with_columns([
            ((pl.col("close") - pl.col(f"high_{window}d")) / pl.col(f"high_{window}d") * 100.0)
            .alias(f"dist_from_high_{window}d"),
            ((pl.col("close") - pl.col(f"low_{window}d")) / pl.col(f"low_{window}d") * 100.0)
            .alias(f"dist_from_low_{window}d")
        ])

        return df

    @staticmethod
    def calculate_all_features(df: pl.DataFrame) -> pl.DataFrame:
        """
        Calculate all technical indicators in one pass.

        This is the main entry point for feature generation.

        Args:
            df: DataFrame with OHLCV columns (time, symbol, open, high, low, close, volume)

        Returns:
            DataFrame with all technical features added
        """
        logger.info(f"Calculating technical features for {df['symbol'][0] if len(df) > 0 else 'unknown'}")

        # Ensure data is sorted by time
        df = df.sort("time")

        # Returns (adjusted for 6 months of data: use max 60-day lookback)
        df = TechnicalFeatures.calculate_returns(df, periods=[1, 5, 20, 60])

        # Volatility
        df = TechnicalFeatures.calculate_volatility(df, windows=[20, 60])

        # Moving averages (adjusted: 20, 50 only, skip 200-day)
        df = TechnicalFeatures.calculate_moving_averages(df, windows=[20, 50])

        # Bollinger Bands
        df = TechnicalFeatures.calculate_bollinger_bands(df, window=20, num_std=2.0)

        # RSI
        df = TechnicalFeatures.calculate_rsi(df, period=14)

        # MACD
        df = TechnicalFeatures.calculate_macd(df, fast=12, slow=26, signal=9)

        # ATR
        df = TechnicalFeatures.calculate_atr(df, period=14)

        # ADX
        df = TechnicalFeatures.calculate_adx(df, period=14)

        # Volume features
        df = TechnicalFeatures.calculate_volume_features(df, windows=[20, 60])

        # Price channels (adjusted: 120-day for 6 months of data)
        df = TechnicalFeatures.calculate_price_channels(df, window=120)

        logger.info(f"Generated {len(df.columns)} total columns (including OHLCV)")

        return df
