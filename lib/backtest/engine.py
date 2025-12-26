"""
Backtesting engine for trading strategies.

Simulates strategy execution day-by-day with realistic transaction costs
and slippage modeling.
"""

import logging
from typing import Optional, Dict, List
from datetime import datetime, timedelta
from dataclasses import dataclass, field

import polars as pl
import numpy as np

from strategies.base import BaseStrategy, Signal
from lib.backtest.metrics import PerformanceMetrics

logger = logging.getLogger(__name__)


@dataclass
class Position:
    """Represents a position in a stock."""
    symbol: str
    shares: float
    entry_price: float
    entry_date: datetime
    current_price: float = 0.0
    current_value: float = 0.0
    pnl: float = 0.0
    pnl_pct: float = 0.0


@dataclass
class Trade:
    """Represents a completed trade."""
    symbol: str
    entry_date: datetime
    exit_date: datetime
    entry_price: float
    exit_price: float
    shares: float
    pnl: float
    pnl_pct: float
    hold_days: int


@dataclass
class BacktestConfig:
    """Configuration for backtest."""
    initial_capital: float = 2_000_000.0  # ₹20L
    commission_pct: float = 0.001  # 0.1% (brokerage + STT + taxes)
    slippage_pct: float = 0.0005  # 0.05% (market impact)
    max_positions: int = 20
    position_size_method: str = "equal"  # "equal", "signal_weight", "kelly"
    rebalance_frequency: int = 21  # Days between rebalances
    allow_shorting: bool = False


class BacktestEngine:
    """
    Backtest engine for trading strategies.

    Simulates day-by-day execution with realistic costs.
    """

    def __init__(self, strategy: BaseStrategy, config: Optional[BacktestConfig] = None):
        """
        Initialize backtest engine.

        Args:
            strategy: Trading strategy to backtest
            config: Backtest configuration
        """
        self.strategy = strategy
        self.config = config or BacktestConfig()

        # State
        self.cash = self.config.initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.equity_curve: List[Dict] = []

        logger.info(f"Initialized backtest engine for strategy: {strategy.name}")
        logger.info(f"Initial capital: ₹{self.config.initial_capital:,.0f}")

    def get_portfolio_value(self, date: datetime) -> float:
        """
        Calculate current portfolio value.

        Args:
            date: Current date

        Returns:
            Total portfolio value (cash + positions)
        """
        position_value = sum(pos.current_value for pos in self.positions.values())
        total_value = self.cash + position_value

        return total_value

    def update_positions(self, price_data: pl.DataFrame, date: datetime):
        """
        Update position values based on current prices.

        Args:
            price_data: DataFrame with current prices
            date: Current date
        """
        for symbol, position in self.positions.items():
            # Get current price
            symbol_data = price_data.filter(
                (pl.col("symbol") == symbol) &
                (pl.col("time") == date)
            )

            if symbol_data.is_empty():
                logger.warning(f"No price data for {symbol} on {date}")
                continue

            current_price = symbol_data["close"][0]

            # Update position
            position.current_price = current_price
            position.current_value = position.shares * current_price
            position.pnl = position.current_value - (position.shares * position.entry_price)
            position.pnl_pct = (current_price / position.entry_price) - 1.0

    def execute_signals(self, signals: List[Signal], price_data: pl.DataFrame, date: datetime):
        """
        Execute trading signals.

        Args:
            signals: List of signals from strategy
            price_data: DataFrame with prices for execution
            date: Current date
        """
        if not signals:
            return

        logger.debug(f"Executing {len(signals)} signals on {date}")

        # Separate buy and sell signals
        buy_signals = [s for s in signals if s.signal_type == 'BUY']
        sell_signals = [s for s in signals if s.signal_type == 'SELL']

        # Close positions not in buy signals
        self._close_positions(buy_signals, price_data, date)

        # Open new positions
        self._open_positions(buy_signals, price_data, date)

    def _close_positions(self, buy_signals: List[Signal], price_data: pl.DataFrame, date: datetime):
        """
        Close positions not in current buy signals.

        Args:
            buy_signals: Current buy signals
            price_data: Price data
            date: Current date
        """
        # Get symbols to keep
        symbols_to_keep = {signal.symbol for signal in buy_signals}

        # Close positions not in signals
        symbols_to_close = [symbol for symbol in self.positions.keys() if symbol not in symbols_to_keep]

        for symbol in symbols_to_close:
            self._close_position(symbol, price_data, date)

    def _close_position(self, symbol: str, price_data: pl.DataFrame, date: datetime):
        """
        Close a single position.

        Args:
            symbol: Symbol to close
            price_data: Price data
            date: Current date
        """
        if symbol not in self.positions:
            return

        position = self.positions[symbol]

        # Get exit price
        symbol_data = price_data.filter(
            (pl.col("symbol") == symbol) &
            (pl.col("time") == date)
        )

        if symbol_data.is_empty():
            logger.warning(f"No price data for {symbol} on {date}, cannot close")
            return

        exit_price = symbol_data["close"][0]

        # Apply slippage (worse price for selling)
        exit_price = exit_price * (1 - self.config.slippage_pct)

        # Calculate proceeds
        proceeds = position.shares * exit_price

        # Apply commission
        commission = proceeds * self.config.commission_pct
        net_proceeds = proceeds - commission

        # Update cash
        self.cash += net_proceeds

        # Calculate PnL
        cost_basis = position.shares * position.entry_price
        pnl = net_proceeds - cost_basis
        pnl_pct = (exit_price / position.entry_price) - 1.0

        # Record trade
        hold_days = (date - position.entry_date).days
        trade = Trade(
            symbol=symbol,
            entry_date=position.entry_date,
            exit_date=date,
            entry_price=position.entry_price,
            exit_price=exit_price,
            shares=position.shares,
            pnl=pnl,
            pnl_pct=pnl_pct,
            hold_days=hold_days
        )
        self.trades.append(trade)

        # Remove position
        del self.positions[symbol]

        logger.debug(f"Closed {symbol}: PnL={pnl:,.0f} ({pnl_pct:.2%}), held {hold_days} days")

    def _open_positions(self, buy_signals: List[Signal], price_data: pl.DataFrame, date: datetime):
        """
        Open new positions from buy signals.

        Args:
            buy_signals: Buy signals
            price_data: Price data
            date: Current date
        """
        if not buy_signals:
            return

        # Calculate position sizes
        position_sizes = self._calculate_position_sizes(buy_signals)

        for signal in buy_signals:
            # Skip if already have position
            if signal.symbol in self.positions:
                continue

            # Get entry price
            symbol_data = price_data.filter(
                (pl.col("symbol") == signal.symbol) &
                (pl.col("time") == date)
            )

            if symbol_data.is_empty():
                logger.warning(f"No price data for {signal.symbol} on {date}, cannot open")
                continue

            entry_price = symbol_data["close"][0]

            # Apply slippage (worse price for buying)
            entry_price = entry_price * (1 + self.config.slippage_pct)

            # Calculate shares to buy
            position_value = position_sizes.get(signal.symbol, 0)

            if position_value == 0:
                continue

            shares = position_value / entry_price

            # Round down to avoid overdraft
            shares = int(shares)

            if shares == 0:
                continue

            # Calculate cost
            cost = shares * entry_price
            commission = cost * self.config.commission_pct
            total_cost = cost + commission

            # Check if enough cash
            if total_cost > self.cash:
                logger.warning(f"Not enough cash for {signal.symbol}: need ₹{total_cost:,.0f}, have ₹{self.cash:,.0f}")
                continue

            # Update cash
            self.cash -= total_cost

            # Create position
            position = Position(
                symbol=signal.symbol,
                shares=shares,
                entry_price=entry_price,
                entry_date=date,
                current_price=entry_price,
                current_value=shares * entry_price,
                pnl=0.0,
                pnl_pct=0.0
            )

            self.positions[signal.symbol] = position

            logger.debug(f"Opened {signal.symbol}: {shares} shares @ ₹{entry_price:.2f} = ₹{cost:,.0f}")

    def _calculate_position_sizes(self, signals: List[Signal]) -> Dict[str, float]:
        """
        Calculate position sizes for each signal.

        Args:
            signals: Buy signals

        Returns:
            Dict mapping symbol to position value (in rupees)
        """
        if not signals:
            return {}

        # Get total available capital
        portfolio_value = self.get_portfolio_value(datetime.now())

        if self.config.position_size_method == "equal":
            # Equal weight across all signals
            n_signals = len(signals)
            position_value = portfolio_value / n_signals

            return {signal.symbol: position_value for signal in signals}

        elif self.config.position_size_method == "signal_weight":
            # Weight by signal.target_weight
            total_weight = sum(signal.target_weight for signal in signals)

            if total_weight == 0:
                # Fall back to equal weight
                position_value = portfolio_value / len(signals)
                return {signal.symbol: position_value for signal in signals}

            return {
                signal.symbol: (signal.target_weight / total_weight) * portfolio_value
                for signal in signals
            }

        else:
            # Default to equal weight
            position_value = portfolio_value / len(signals)
            return {signal.symbol: position_value for signal in signals}

    def run(self,
            features_df: pl.DataFrame,
            start_date: datetime,
            end_date: datetime) -> Dict:
        """
        Run backtest.

        This is the main entry point.

        Args:
            features_df: DataFrame with features for all stocks
            start_date: Backtest start date
            end_date: Backtest end date

        Returns:
            Dictionary with backtest results
        """
        logger.info("=" * 80)
        logger.info(f"Starting backtest: {start_date} to {end_date}")
        logger.info(f"Strategy: {self.strategy.name}")
        logger.info("=" * 80)

        # Get unique dates
        # Convert Python datetime to timezone-aware Polars datetime
        start_ts = pl.lit(start_date).cast(pl.Datetime("us", "UTC"))
        end_ts = pl.lit(end_date).cast(pl.Datetime("us", "UTC"))

        dates = features_df.filter(
            (pl.col("time") >= start_ts) &
            (pl.col("time") <= end_ts)
        )["time"].unique().sort()

        if len(dates) == 0:
            logger.error("No dates in backtest period")
            return {}

        logger.info(f"Backtesting {len(dates)} trading days")

        # Iterate through each date
        for i, date in enumerate(dates):
            if i % 50 == 0:
                logger.info(f"Progress: {i}/{len(dates)} days ({i/len(dates)*100:.1f}%)")

            # Get data for this date (all stocks)
            day_data = features_df.filter(pl.col("time") == date)

            if day_data.is_empty():
                continue

            # Update position values
            self.update_positions(day_data, date)

            # Generate signals
            signals = self.strategy.generate_signals(day_data, date)

            # Execute signals
            if signals:
                self.execute_signals(signals, day_data, date)

            # Record equity
            portfolio_value = self.get_portfolio_value(date)
            self.equity_curve.append({
                "date": date,
                "equity": portfolio_value,
                "cash": self.cash,
                "positions_value": portfolio_value - self.cash,
                "n_positions": len(self.positions)
            })

        # Close all positions at end
        final_date = dates[-1]
        final_data = features_df.filter(pl.col("time") == final_date)
        for symbol in list(self.positions.keys()):
            self._close_position(symbol, final_data, final_date)

        logger.info("=" * 80)
        logger.info("Backtest complete!")
        logger.info(f"Total trades: {len(self.trades)}")
        logger.info(f"Final equity: ₹{self.get_portfolio_value(final_date):,.0f}")
        logger.info("=" * 80)

        # Calculate metrics
        results = self._generate_results()

        return results

    def _generate_results(self) -> Dict:
        """
        Generate backtest results.

        Returns:
            Dictionary with all backtest results
        """
        # Convert equity curve to DataFrame
        equity_df = pl.DataFrame(self.equity_curve)

        # Calculate metrics
        metrics = PerformanceMetrics.calculate_all_metrics(equity_df)

        # Trade statistics
        if self.trades:
            winning_trades = [t for t in self.trades if t.pnl > 0]
            losing_trades = [t for t in self.trades if t.pnl < 0]

            avg_win = np.mean([t.pnl for t in winning_trades]) if winning_trades else 0
            avg_loss = np.mean([t.pnl for t in losing_trades]) if losing_trades else 0
            avg_hold_days = np.mean([t.hold_days for t in self.trades])

            trade_stats = {
                "total_trades": len(self.trades),
                "winning_trades": len(winning_trades),
                "losing_trades": len(losing_trades),
                "avg_win": avg_win,
                "avg_loss": avg_loss,
                "avg_hold_days": avg_hold_days,
            }
        else:
            trade_stats = {}

        results = {
            "metrics": metrics,
            "trade_stats": trade_stats,
            "equity_curve": equity_df,
            "trades": self.trades,
            "final_equity": self.get_portfolio_value(datetime.now()),
            "initial_equity": self.config.initial_capital
        }

        return results

    def print_results(self, results: Dict):
        """
        Print backtest results.

        Args:
            results: Results dictionary from run()
        """
        print("\n" + "=" * 80)
        print(f"BACKTEST RESULTS: {self.strategy.name}")
        print("=" * 80)

        # Print metrics
        PerformanceMetrics.print_metrics(results["metrics"])

        # Print trade statistics
        if results.get("trade_stats"):
            stats = results["trade_stats"]
            print("\nTrade Statistics:")
            print(f"  Total Trades:        {stats['total_trades']}")
            print(f"  Winning Trades:      {stats['winning_trades']} ({stats['winning_trades']/stats['total_trades']*100:.1f}%)")
            print(f"  Losing Trades:       {stats['losing_trades']} ({stats['losing_trades']/stats['total_trades']*100:.1f}%)")
            print(f"  Avg Win:             ₹{stats['avg_win']:,.0f}")
            print(f"  Avg Loss:            ₹{stats['avg_loss']:,.0f}")
            print(f"  Avg Hold Days:       {stats['avg_hold_days']:.1f}")

        print("\n" + "=" * 80)
