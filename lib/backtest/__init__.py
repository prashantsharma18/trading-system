"""
Backtesting framework for trading strategies.

This module provides tools for:
- Simulating strategy execution on historical data
- Calculating performance metrics (Sharpe, max DD, etc.)
- Walk-forward validation
- Transaction cost modeling
"""

try:
    from lib.backtest.engine import BacktestEngine
    __all__ = ["BacktestEngine"]
except ImportError:
    __all__ = []

try:
    from lib.backtest.metrics import PerformanceMetrics
    __all__.append("PerformanceMetrics")
except ImportError:
    pass

try:
    from lib.backtest.portfolio import Portfolio
    __all__.append("Portfolio")
except ImportError:
    pass
