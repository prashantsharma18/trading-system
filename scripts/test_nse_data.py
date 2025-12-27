#!/usr/bin/env python3
"""
Test NSE data fetcher using archives.

This tests fetching real data from NSE archives (bhav copies).
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.data_sources.nse_data_fetcher import NSEDataFetcher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Test NSE data fetcher."""
    logger.info("=" * 80)
    logger.info("NSE DATA FETCHER TEST")
    logger.info("=" * 80)

    fetcher = NSEDataFetcher(rate_limit_delay=0.5)

    # Test 1: Get Nifty 50 symbols
    logger.info("\nTest 1: Fetching Nifty 50 symbols...")
    symbols = fetcher.get_nifty50_symbols()

    if symbols:
        logger.info(f"✅ Got {len(symbols)} symbols")
        logger.info(f"First 10: {symbols[:10]}")
    else:
        logger.error("❌ Failed to get symbols")
        return 1

    # Test 2: Fetch recent data for one stock
    logger.info("\nTest 2: Fetching recent data for RELIANCE...")

    # Fetch data from early December 2024 (should have archives)
    end_date = datetime(2024, 12, 10)
    start_date = datetime(2024, 12, 1)

    df = fetcher.fetch_historical_data("RELIANCE", start_date, end_date)

    if df is not None and len(df) > 0:
        logger.info(f"✅ Got {len(df)} rows")
        print("\nData:")
        print(df)
    else:
        logger.error("❌ Failed to fetch data")
        return 1

    logger.info("\n" + "=" * 80)
    logger.info("✅ ALL TESTS PASSED")
    logger.info("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
