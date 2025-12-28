#!/usr/bin/env python3
"""
Run historical data backfill.

Simple script to backfill historical equity data without Prefect.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.data.equity_ingestion import backfill_historical_data
from lib.database import init_database, close_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run historical backfill."""
    logger.info("=" * 80)
    logger.info("HISTORICAL DATA BACKFILL")
    logger.info("=" * 80)

    try:
        # Initialize database
        logger.info("\n1. Initializing database connection...")
        init_database()

        # Date range: last 180 days (6 months)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=180)

        logger.info(f"\n2. Backfilling data from {start_date.date()} to {end_date.date()}")
        logger.info("   Symbol list: Nifty 50")
        logger.info("   Date range: 6 months (~180 days)")
        logger.info("   Yahoo fallback: Enabled")

        # Run backfill
        result = backfill_historical_data(
            start_date=start_date,
            end_date=end_date,
            symbols=None,  # None = Nifty 50
            use_yahoo_fallback=True
        )

        # Print summary
        logger.info("\n" + "=" * 80)
        logger.info("BACKFILL COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Success: {result.success}")
        logger.info(f"Rows ingested: {result.rows_ingested}")
        logger.info(f"Rows failed: {result.rows_failed}")
        logger.info(f"Duration: {result.duration_seconds:.2f}s")
        logger.info(f"Success rate: {result.success_rate:.2f}%")

        if result.error_message:
            logger.error(f"Error: {result.error_message}")

        logger.info("=" * 80)

        return 0 if result.success else 1

    except Exception as e:
        logger.error(f"\n❌ Backfill failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
