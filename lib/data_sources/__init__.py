"""
Data sources for fetching market data.

This module provides interfaces to various data providers:
- NSE India - Using NSE Archives (bhav copies) - WORKING in Docker
- Yahoo Finance - Backup/fallback data source
"""

__all__ = []

try:
    from lib.data_sources.nse_data_fetcher import NSEDataFetcher
    __all__.append("NSEDataFetcher")
except ImportError:
    pass

try:
    from lib.data_sources.yahoo_fetcher import YahooFetcher
    __all__.append("YahooFetcher")
except ImportError:
    pass
