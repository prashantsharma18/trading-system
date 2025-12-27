#!/usr/bin/env python3
"""
Backfill sentiment data from Economic Times RSS.

Fetches news sentiment for stocks in the equity_ohlcv table.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from lib.data.sentiment_scraper import backfill_sentiment
from lib.database import init_database, close_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run sentiment backfill."""
    try:
        init_database()
        count = backfill_sentiment(days_back=30)

        logger.info("\n" + "=" * 80)
        logger.info(f"✅ Backfilled {count} sentiment records")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Sentiment backfill failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
