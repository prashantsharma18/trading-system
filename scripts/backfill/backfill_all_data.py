#!/usr/bin/env python3
"""
Unified data backfill script.

Backfills all data types:
1. Equity OHLCV (NSE + Yahoo)
2. Cross-asset (Nifty, USD/INR, VIX, Gold, Crude, SPX)
3. Fundamentals (Screener.in)
4. Analyst data (MoneyControl)
5. News sentiment (Economic Times)

Runs all database migrations and loads historical data.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.database import init_database, close_database, db, text
from lib.data.equity_ingestion import backfill_historical_data
from lib.data.cross_asset_ingestion import backfill_cross_asset_data
from lib.data.fundamentals_scraper import backfill_fundamentals
# from lib.data.analyst_scraper import MoneyControlScraper  # Will implement mapping
from lib.data.sentiment_scraper import backfill_sentiment

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def run_migrations():
    """Run all database migrations."""
    logger.info("=" * 80)
    logger.info("RUNNING DATABASE MIGRATIONS")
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
        # Use raw connection for migrations (SQLAlchemy text() doesn't handle multi-statement SQL well)
        import psycopg2
        from lib.config import get_settings

        settings = get_settings()
        conn = psycopg2.connect(str(settings.database_url))
        conn.autocommit = True
        cursor = conn.cursor()

        for migration_file in migrations:
            logger.info(f"Running migration: {migration_file}")

            file_path = os.path.join(migrations_dir, migration_file)

            if not os.path.exists(file_path):
                logger.warning(f"Migration file not found: {file_path}")
                continue

            with open(file_path, 'r') as f:
                migration_sql = f.read()

            # Execute the entire migration file
            cursor.execute(migration_sql)

            logger.info(f"✅ {migration_file} complete")

        cursor.close()
        conn.close()

        logger.info("=" * 80)
        logger.info("✅ ALL MIGRATIONS COMPLETE")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Migration failed: {e}", exc_info=True)
        raise


def main():
    """Run complete data backfill."""
    logger.info("=" * 80)
    logger.info("COMPREHENSIVE DATA BACKFILL")
    logger.info("=" * 80)
    logger.info("This will backfill:")
    logger.info("  1. Equity OHLCV (6 months)")
    logger.info("  2. Cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)")
    logger.info("  3. Fundamentals (P/E, ROE, etc.)")
    logger.info("  4. News sentiment (last 30 days)")
    logger.info("=" * 80)

    try:
        # Initialize database
        logger.info("\n1. Initializing database connection...")
        init_database()

        # Skip migrations - tables already created via scripts/run_migrations.py
        # If needed, run migrations separately first
        logger.info("\n2. Skipping migrations (run scripts/run_migrations.py if needed)...")

        # Date range for historical data
        end_date = datetime.now()
        start_date = end_date - timedelta(days=180)  # 6 months

        # Step 3: Backfill equity OHLCV
        logger.info("\n3. Backfilling equity OHLCV data...")
        logger.info(f"   Date range: {start_date.date()} to {end_date.date()}")

        equity_result = backfill_historical_data(
            start_date=start_date,
            end_date=end_date,
            symbols=None,  # Nifty 50
            use_yahoo_fallback=True
        )

        logger.info(f"   ✅ Equity: {equity_result.rows_ingested} rows, "
                   f"{equity_result.success_rate:.1f}% success")

        # Step 4: Backfill cross-asset data
        logger.info("\n4. Backfilling cross-asset data...")

        cross_asset_count = backfill_cross_asset_data(start_date, end_date)
        logger.info(f"   ✅ Cross-asset: {cross_asset_count} data points")

        # Step 5: Backfill fundamentals
        logger.info("\n5. Backfilling fundamentals...")

        fundamentals_count = backfill_fundamentals(symbols=None)  # Nifty 50
        logger.info(f"   ✅ Fundamentals: {fundamentals_count} stocks")

        # Step 6: Backfill sentiment
        logger.info("\n6. Backfilling news sentiment...")

        sentiment_count = backfill_sentiment(symbols=None, days_back=30)
        logger.info(f"   ✅ Sentiment: {sentiment_count} news items")

        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("✅ COMPREHENSIVE BACKFILL COMPLETE")
        logger.info("=" * 80)
        logger.info("Summary:")
        logger.info(f"  • Equity OHLCV: {equity_result.rows_ingested:,} rows")
        logger.info(f"  • Cross-asset: {cross_asset_count:,} data points")
        logger.info(f"  • Fundamentals: {fundamentals_count} stocks")
        logger.info(f"  • Sentiment: {sentiment_count} news items")
        logger.info("=" * 80)
        logger.info("\nNext steps:")
        logger.info("  1. Generate features: python scripts/test_features.py")
        logger.info("  2. Retrain models: python scripts/train_models.py")
        logger.info("  3. Generate predictions: python scripts/generate_predictions.py")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Backfill failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
