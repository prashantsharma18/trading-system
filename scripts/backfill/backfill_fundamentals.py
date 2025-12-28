#!/usr/bin/env python3
"""
Backfill fundamentals data from Screener.in.

Fetches fundamental metrics for stocks in the equity_ohlcv table.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from lib.data.fundamentals_scraper import backfill_fundamentals
from lib.database import init_database, close_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run fundamentals backfill."""
    try:
        init_database()
        count = backfill_fundamentals()

        logger.info("\n" + "=" * 80)
        logger.info(f"✅ Backfilled fundamentals for {count} stocks")
        logger.info("=" * 80)

        return 0 if count > 0 else 1

    except Exception as e:
        logger.error(f"\n❌ Fundamentals backfill failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
