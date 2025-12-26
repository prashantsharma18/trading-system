"""
Performance metrics for backtesting.

Calculates standard quant metrics: Sharpe, Sortino, Max DD, Win Rate, etc.
"""

import logging
from typing import Optional, Dict
from datetime import datetime

import polars as pl
import numpy as np

logger = logging.getLogger(__name__)


class PerformanceMetrics:
    """
    Calculate performance metrics for backtest results.

    All metrics are annualized where applicable.
    """

    TRADING_DAYS_PER_YEAR = 252

    @staticmethod
    def calculate_returns(equity_curve: pl.DataFrame) -> pl.DataFrame:
        """
        Calculate returns from equity curve.

        Args:
            equity_curve: DataFrame with 'date' and 'equity' columns

        Returns:
            DataFrame with returns added
        """
        df = equity_curve.sort("date")

        df = df.with_columns([
            (pl.col("equity") / pl.col("equity").shift(1) - 1.0).alias("returns")
        ])

        return df

    @staticmethod
    def sharpe_ratio(returns: np.ndarray, risk_free_rate: float = 0.06) -> float:
        """
        Calculate annualized Sharpe ratio.

        Args:
            returns: Daily returns (as decimal, e.g., 0.01 for 1%)
            risk_free_rate: Annual risk-free rate (default 6% for India)

        Returns:
            Annualized Sharpe ratio
        """
        if len(returns) == 0:
            return 0.0

        # Remove NaN values
        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            return 0.0

        # Daily risk-free rate
        daily_rf = (1 + risk_free_rate) ** (1 / PerformanceMetrics.TRADING_DAYS_PER_YEAR) - 1

        # Excess returns
        excess_returns = returns - daily_rf

        # Annualized Sharpe
        if excess_returns.std() == 0:
            return 0.0

        sharpe = (excess_returns.mean() / excess_returns.std()) * np.sqrt(PerformanceMetrics.TRADING_DAYS_PER_YEAR)

        return sharpe

    @staticmethod
    def sortino_ratio(returns: np.ndarray, risk_free_rate: float = 0.06, target_return: float = 0.0) -> float:
        """
        Calculate annualized Sortino ratio.

        Like Sharpe but only penalizes downside volatility.

        Args:
            returns: Daily returns
            risk_free_rate: Annual risk-free rate
            target_return: Target return threshold (default 0)

        Returns:
            Annualized Sortino ratio
        """
        if len(returns) == 0:
            return 0.0

        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            return 0.0

        # Daily risk-free rate
        daily_rf = (1 + risk_free_rate) ** (1 / PerformanceMetrics.TRADING_DAYS_PER_YEAR) - 1

        # Excess returns
        excess_returns = returns - daily_rf

        # Downside returns (below target)
        downside_returns = returns[returns < target_return]

        if len(downside_returns) == 0:
            return np.inf

        downside_std = downside_returns.std()

        if downside_std == 0:
            return 0.0

        sortino = (excess_returns.mean() / downside_std) * np.sqrt(PerformanceMetrics.TRADING_DAYS_PER_YEAR)

        return sortino

    @staticmethod
    def max_drawdown(equity_curve: np.ndarray) -> Dict[str, float]:
        """
        Calculate maximum drawdown.

        Args:
            equity_curve: Array of portfolio values over time

        Returns:
            Dict with max_drawdown (as decimal), max_dd_duration (days), recovery_date
        """
        if len(equity_curve) == 0:
            return {"max_drawdown": 0.0, "max_dd_duration": 0, "recovery_date": None}

        # Calculate running maximum
        running_max = np.maximum.accumulate(equity_curve)

        # Calculate drawdown at each point
        drawdown = (equity_curve - running_max) / running_max

        # Max drawdown
        max_dd = drawdown.min()

        # Find drawdown duration
        max_dd_idx = drawdown.argmin()

        # Find when drawdown started (last peak before max dd)
        dd_start_idx = 0
        for i in range(max_dd_idx, -1, -1):
            if drawdown[i] == 0:
                dd_start_idx = i
                break

        dd_duration = max_dd_idx - dd_start_idx

        # Find recovery date (when equity exceeds previous peak)
        recovery_idx = None
        peak_value = running_max[max_dd_idx]
        for i in range(max_dd_idx + 1, len(equity_curve)):
            if equity_curve[i] >= peak_value:
                recovery_idx = i
                break

        return {
            "max_drawdown": max_dd,
            "max_dd_duration": dd_duration,
            "recovery_idx": recovery_idx
        }

    @staticmethod
    def win_rate(returns: np.ndarray) -> float:
        """
        Calculate percentage of winning days.

        Args:
            returns: Daily returns

        Returns:
            Win rate (0-1)
        """
        if len(returns) == 0:
            return 0.0

        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            return 0.0

        winning_days = (returns > 0).sum()
        total_days = len(returns)

        return winning_days / total_days

    @staticmethod
    def profit_factor(returns: np.ndarray) -> float:
        """
        Calculate profit factor (gross profits / gross losses).

        Args:
            returns: Daily returns

        Returns:
            Profit factor
        """
        if len(returns) == 0:
            return 0.0

        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            return 0.0

        gross_profits = returns[returns > 0].sum()
        gross_losses = abs(returns[returns < 0].sum())

        if gross_losses == 0:
            return np.inf if gross_profits > 0 else 0.0

        return gross_profits / gross_losses

    @staticmethod
    def calmar_ratio(returns: np.ndarray, equity_curve: np.ndarray) -> float:
        """
        Calculate Calmar ratio (annual return / max drawdown).

        Args:
            returns: Daily returns
            equity_curve: Portfolio values over time

        Returns:
            Calmar ratio
        """
        if len(returns) == 0 or len(equity_curve) == 0:
            return 0.0

        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            return 0.0

        # Annualized return
        total_return = (equity_curve[-1] / equity_curve[0]) - 1
        years = len(equity_curve) / PerformanceMetrics.TRADING_DAYS_PER_YEAR
        annual_return = (1 + total_return) ** (1 / years) - 1

        # Max drawdown
        max_dd = abs(PerformanceMetrics.max_drawdown(equity_curve)["max_drawdown"])

        if max_dd == 0:
            return np.inf if annual_return > 0 else 0.0

        return annual_return / max_dd

    @staticmethod
    def calculate_all_metrics(equity_curve_df: pl.DataFrame,
                              risk_free_rate: float = 0.06) -> Dict[str, float]:
        """
        Calculate all performance metrics.

        This is the main entry point for performance analysis.

        Args:
            equity_curve_df: DataFrame with 'date' and 'equity' columns
            risk_free_rate: Annual risk-free rate (default 6%)

        Returns:
            Dictionary of all metrics
        """
        logger.info("Calculating performance metrics")

        # Calculate returns
        df = PerformanceMetrics.calculate_returns(equity_curve_df)

        # Extract arrays
        returns = df["returns"].to_numpy()
        equity = df["equity"].to_numpy()

        # Remove NaN from returns (first day has no return)
        returns = returns[~np.isnan(returns)]

        if len(returns) == 0:
            logger.warning("No returns to calculate metrics")
            return {}

        # Calculate total return
        total_return = (equity[-1] / equity[0]) - 1

        # Calculate annualized return
        years = len(equity) / PerformanceMetrics.TRADING_DAYS_PER_YEAR
        annual_return = (1 + total_return) ** (1 / years) - 1

        # Sharpe ratio
        sharpe = PerformanceMetrics.sharpe_ratio(returns, risk_free_rate)

        # Sortino ratio
        sortino = PerformanceMetrics.sortino_ratio(returns, risk_free_rate)

        # Max drawdown
        dd_stats = PerformanceMetrics.max_drawdown(equity)

        # Win rate
        win_rate = PerformanceMetrics.win_rate(returns)

        # Profit factor
        profit_factor = PerformanceMetrics.profit_factor(returns)

        # Calmar ratio
        calmar = PerformanceMetrics.calmar_ratio(returns, equity)

        # Volatility
        annual_vol = returns.std() * np.sqrt(PerformanceMetrics.TRADING_DAYS_PER_YEAR)

        metrics = {
            "total_return": total_return,
            "annual_return": annual_return,
            "annual_volatility": annual_vol,
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "max_drawdown": dd_stats["max_drawdown"],
            "max_dd_duration": dd_stats["max_dd_duration"],
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "calmar_ratio": calmar,
            "total_trades": len(returns),
        }

        logger.info(f"Metrics calculated: Sharpe={sharpe:.2f}, Max DD={dd_stats['max_drawdown']:.2%}")

        return metrics

    @staticmethod
    def print_metrics(metrics: Dict[str, float]):
        """
        Pretty print performance metrics.

        Args:
            metrics: Dictionary of metrics from calculate_all_metrics()
        """
        print("\n" + "=" * 60)
        print("BACKTEST PERFORMANCE METRICS")
        print("=" * 60)

        print(f"\nReturns:")
        print(f"  Total Return:        {metrics.get('total_return', 0):.2%}")
        print(f"  Annual Return:       {metrics.get('annual_return', 0):.2%}")
        print(f"  Annual Volatility:   {metrics.get('annual_volatility', 0):.2%}")

        print(f"\nRisk-Adjusted Returns:")
        print(f"  Sharpe Ratio:        {metrics.get('sharpe_ratio', 0):.2f}")
        print(f"  Sortino Ratio:       {metrics.get('sortino_ratio', 0):.2f}")
        print(f"  Calmar Ratio:        {metrics.get('calmar_ratio', 0):.2f}")

        print(f"\nDrawdown:")
        print(f"  Max Drawdown:        {metrics.get('max_drawdown', 0):.2%}")
        print(f"  Max DD Duration:     {metrics.get('max_dd_duration', 0)} days")

        print(f"\nTrade Statistics:")
        print(f"  Win Rate:            {metrics.get('win_rate', 0):.2%}")
        print(f"  Profit Factor:       {metrics.get('profit_factor', 0):.2f}")
        print(f"  Total Trades:        {metrics.get('total_trades', 0)}")

        print("=" * 60 + "\n")
