#!/usr/bin/env python3
"""
Backfill cross-asset data.

Fetches historical data for Nifty 50, USD/INR, India VIX, Gold, Crude, and SPX.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.data.cross_asset_ingestion import backfill_cross_asset_data
from lib.database import init_database, close_database, db, text

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def run_migration():
    """Run database migration to create cross_asset table."""
    logger.info("Running cross_asset table migration...")

    try:
        with db.get_session() as session:
            # Read migration file
            migration_file = os.path.join(
                os.path.dirname(__file__),
                '..',
                'db',
                'migrations',
                '003_create_cross_asset_table.sql'
            )

            with open(migration_file, 'r') as f:
                migration_sql = f.read()

            # Execute migration
            session.execute(text(migration_sql))
            session.commit()

        logger.info("✅ Migration complete")

    except Exception as e:
        logger.error(f"Migration failed: {e}", exc_info=True)
        raise


def main():
    """Backfill cross-asset data."""
    logger.info("=" * 80)
    logger.info("CROSS-ASSET DATA BACKFILL")
    logger.info("=" * 80)

    try:
        # Initialize database
        logger.info("\n1. Initializing database connection...")
        init_database()

        # Skip migration - table already created via manual migration
        # If needed, run: scripts/run_migrations.py

        # Date range: last 730 days (2 years) - match equity data backfill
        end_date = datetime.now()
        start_date = end_date - timedelta(days=730)

        logger.info(f"\n2. Backfilling cross-asset data from {start_date.date()} to {end_date.date()}")
        logger.info("   Assets: Nifty 50, USD/INR, India VIX, Gold, Crude, S&P 500")
        logger.info("   Source: Yahoo Finance (free)")
        logger.info("   Duration: 2 years (~730 days, ~504 trading days)")

        # Run backfill
        data_points = backfill_cross_asset_data(start_date, end_date)

        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("✅ CROSS-ASSET BACKFILL COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Data points ingested: {data_points}")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Cross-asset backfill failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
