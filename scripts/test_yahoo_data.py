#!/usr/bin/env python3
"""
Test Yahoo Finance data fetcher.

This tests fetching real data from Yahoo Finance using the Screeni-py approach.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime

from lib.data_sources.yahoo_fetcher import YahooFetcher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Test Yahoo Finance data fetcher."""
    logger.info("=" * 80)
    logger.info("YAHOO FINANCE FETCHER TEST")
    logger.info("=" * 80)

    fetcher = YahooFetcher(rate_limit_delay=0.5)

    # Test: Fetch recent data for RELIANCE
    logger.info("\nTest: Fetching recent data for RELIANCE...")

    # Fetch data from early December 2024
    end_date = datetime(2024, 12, 10)
    start_date = datetime(2024, 12, 1)

    df = fetcher.fetch_equity_history("RELIANCE", start_date, end_date)

    if df is not None and len(df) > 0:
        logger.info(f"✅ Got {len(df)} rows")
        print("\nData:")
        print(df)
    else:
        logger.error("❌ Failed to fetch data")
        return 1

    logger.info("\n" + "=" * 80)
    logger.info("✅ TEST PASSED")
    logger.info("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
