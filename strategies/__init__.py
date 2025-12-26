"""
Trading strategies for the system.

This package contains implementations of various trading strategies:
- V1 Strategies (core alpha generators)
- V2 Strategies (advanced features)
"""

from strategies.base import BaseStrategy, Signal

__all__ = [
    "BaseStrategy",
    "Signal",
]

# Import strategies as they're created
try:
    from strategies.momentum import MomentumStrategy
    __all__.append("MomentumStrategy")
except ImportError:
    pass

try:
    from strategies.gbdt_forecaster import GBDTForecaster
    __all__.append("GBDTForecaster")
except ImportError:
    pass
