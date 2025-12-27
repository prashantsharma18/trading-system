#!/usr/bin/env python3
"""
Run database migrations for new tables.

Creates tables for:
- market_data.cross_asset
- market_data.fundamentals
- market_data.analyst_data
- market_data.news_sentiment
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
import psycopg2

from lib.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run all migrations."""
    logger.info("=" * 80)
    logger.info("DATABASE MIGRATIONS")
    logger.info("=" * 80)

    migrations_dir = os.path.join(
        os.path.dirname(__file__),
        '..',
        'db',
        'migrations'
    )

    migrations = [
        '003_create_cross_asset_table.sql',
        '004_create_fundamentals_table.sql',
        '005_create_analyst_sentiment_tables.sql',
    ]

    try:
        # Get database connection
        settings = get_settings()
        conn = psycopg2.connect(str(settings.database_url))
        conn.autocommit = True
        cursor = conn.cursor()

        logger.info(f"Connected to database successfully")

        for migration_file in migrations:
            logger.info(f"\nRunning migration: {migration_file}")

            file_path = os.path.join(migrations_dir, migration_file)

            if not os.path.exists(file_path):
                logger.error(f"Migration file not found: {file_path}")
                continue

            with open(file_path, 'r') as f:
                migration_sql = f.read()

            # Execute the migration
            cursor.execute(migration_sql)

            logger.info(f"✅ {migration_file} complete")

        cursor.close()
        conn.close()

        logger.info("\n" + "=" * 80)
        logger.info("✅ ALL MIGRATIONS COMPLETE")
        logger.info("=" * 80)
        logger.info("\nNew tables created:")
        logger.info("  • market_data.cross_asset")
        logger.info("  • market_data.fundamentals")
        logger.info("  • market_data.analyst_data")
        logger.info("  • market_data.news_sentiment")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Migration failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
