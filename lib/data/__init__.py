"""
Data ingestion modules for the trading system.

Provides ingestion from multiple free data sources:
- NSE Bhav Copy (Daily OHLCV)
- Yahoo Finance (Cross-asset data)
- NSE Options Chain (Options data)
- Web scraping for fundamentals
"""

from lib.data.base import DataSource, IngestionResult
from lib.data.nse_ingestion import NSEBhavCopyIngestion
from lib.data.yahoo_ingestion import YahooFinanceIngestion

__all__ = [
    "DataSource",
    "IngestionResult",
    "NSEBhavCopyIngestion",
    "YahooFinanceIngestion",
]
