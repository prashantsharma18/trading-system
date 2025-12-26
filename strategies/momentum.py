"""
Cross-Sectional Momentum Strategy.

This strategy ranks stocks by their past returns and buys the top performers.

Strategy Logic:
1. Calculate 6-month (126-day) returns for all stocks
2. Rank stocks by returns
3. Long top 20% (high momentum)
4. Rebalance monthly

Expected Performance:
- Sharpe: 1.2-1.5
- Max DD: -15%
- Win Rate: 45-50%
"""

import logging
from datetime import datetime
from typing import List, Optional

import polars as pl
import numpy as np

from strategies.base import BaseStrategy, Signal

logger = logging.getLogger(__name__)


class MomentumStrategy(BaseStrategy):
    """
    Cross-sectional momentum strategy.

    Buys stocks with strong 6-month momentum.
    """

    def __init__(self, config: Optional[dict] = None):
        """
        Initialize momentum strategy.

        Config parameters:
            lookback_period: Number of days for momentum calculation (default: 126 = 6 months)
            top_pct: Percentage of top stocks to buy (default: 0.20 = top 20%)
            max_positions: Maximum number of positions (default: 20)
            min_price: Minimum stock price (default: 50)
            min_volume: Minimum daily volume (default: 1M)
            rebalance_days: Days between rebalances (default: 21 = ~monthly)
        """
        default_config = {
            "lookback_period": 126,  # 6 months
            "top_pct": 0.20,  # Top 20%
            "max_positions": 20,
            "min_price": 50.0,
            "min_volume": 1_000_000.0,
            "rebalance_days": 21  # ~monthly
        }

        # Merge with provided config
        if config:
            default_config.update(config)

        super().__init__(name="momentum", config=default_config)

        # State
        self.last_rebalance_date: Optional[datetime] = None

    def get_required_features(self) -> List[str]:
        """
        Required features for momentum strategy.

        Returns:
            List of required feature names
        """
        lookback = self.get_config("lookback_period", 126)

        return [
            "time",
            "symbol",
            "close",
            "volume",
            f"return_{lookback}d",  # e.g., return_126d
        ]

    def should_rebalance(self, date: datetime) -> bool:
        """
        Check if portfolio should be rebalanced.

        Args:
            date: Current date

        Returns:
            True if should rebalance
        """
        if self.last_rebalance_date is None:
            return True

        days_since_rebalance = (date - self.last_rebalance_date).days
        rebalance_days = self.get_config("rebalance_days", 21)

        return days_since_rebalance >= rebalance_days

    def generate_signals(self, df: pl.DataFrame, date: datetime) -> List[Signal]:
        """
        Generate momentum signals for a given date.

        Args:
            df: DataFrame with features for all stocks
            date: Date to generate signals for

        Returns:
            List of Signal objects
        """
        # Check if we should rebalance
        if not self.should_rebalance(date):
            self.logger.debug(f"Skipping rebalance on {date}")
            return []

        self.logger.info(f"Generating momentum signals for {date}")

        # Validate features
        if not self.validate_features(df):
            self.logger.error("Missing required features")
            return []

        # Filter universe (liquidity, price)
        min_price = self.get_config("min_price", 50.0)
        min_volume = self.get_config("min_volume", 1_000_000.0)

        df_filtered = self.filter_universe(
            df, date,
            min_price=min_price,
            min_volume=min_volume
        )

        if df_filtered.is_empty():
            self.logger.warning(f"No stocks pass filters on {date}")
            return []

        # Get momentum column name
        lookback = self.get_config("lookback_period", 126)
        momentum_col = f"return_{lookback}d"

        # Remove stocks with null momentum
        df_filtered = df_filtered.filter(pl.col(momentum_col).is_not_null())

        if df_filtered.is_empty():
            self.logger.warning(f"No stocks have valid momentum on {date}")
            return []

        # Rank by momentum
        df_ranked = self.rank_stocks(df_filtered, momentum_col, ascending=False)

        # Determine number of stocks to buy (top X%)
        total_stocks = len(df_ranked)
        top_pct = self.get_config("top_pct", 0.20)
        max_positions = self.get_config("max_positions", 20)

        n_to_buy = min(int(total_stocks * top_pct), max_positions)

        if n_to_buy == 0:
            self.logger.warning(f"No stocks to buy (universe too small)")
            return []

        # Select top N stocks
        df_top = df_ranked.head(n_to_buy)

        self.logger.info(f"Selected {n_to_buy} stocks out of {total_stocks}")

        # Generate BUY signals
        signals = []

        for row in df_top.iter_rows(named=True):
            # Calculate confidence based on rank
            # Top-ranked stocks get higher confidence
            rank = row["rank"]
            confidence = 1.0 - (rank - 1) / n_to_buy  # Linear decay from 1.0 to ~0

            signal = Signal(
                symbol=row["symbol"],
                date=date,
                signal_type='BUY',
                confidence=confidence,
                metadata={
                    "momentum": row[momentum_col],
                    "rank": rank,
                    "price": row["close"],
                    "volume": row["volume"]
                }
            )

            signals.append(signal)

        # Calculate equal weights
        signals = self.calculate_portfolio_weights(signals, weighting_scheme="equal")

        # Update rebalance date
        self.last_rebalance_date = date

        self.logger.info(f"Generated {len(signals)} BUY signals")

        return signals

    def get_performance_metrics(self, df: pl.DataFrame) -> dict:
        """
        Calculate strategy-specific performance metrics.

        Args:
            df: DataFrame with historical data

        Returns:
            Dictionary of metrics
        """
        lookback = self.get_config("lookback_period", 126)
        momentum_col = f"return_{lookback}d"

        if momentum_col not in df.columns:
            return {}

        # Calculate momentum factor statistics
        df_valid = df.filter(pl.col(momentum_col).is_not_null())

        if df_valid.is_empty():
            return {}

        metrics = {
            "avg_momentum": df_valid[momentum_col].mean(),
            "median_momentum": df_valid[momentum_col].median(),
            "momentum_std": df_valid[momentum_col].std(),
            "positive_momentum_pct": (df_valid[momentum_col] > 0).sum() / len(df_valid) * 100
        }

        return metrics
