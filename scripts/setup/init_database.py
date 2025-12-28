#!/usr/bin/env python3
"""
Initialize trading system database schema.

Creates all necessary schemas, tables, and TimescaleDB hypertables.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from sqlalchemy import text

from lib.database import init_database, db
from lib.models.market_data import init_market_data_schema

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Initialize database schema."""
    logger.info("=" * 80)
    logger.info("DATABASE SCHEMA INITIALIZATION")
    logger.info("=" * 80)

    try:
        # Initialize database connection
        logger.info("\n1. Initializing database connection...")
        init_database()
        logger.info("✅ Database connection established")

        # Initialize market data schema (creates schemas, tables, hypertables)
        logger.info("\n2. Creating schemas and tables...")
        init_market_data_schema(db.engine)
        logger.info("✅ Market data schema initialized")

        # Verify tables were created
        logger.info("\n3. Verifying tables...")
        with db.get_session() as session:
            # Check market_data schema
            result = session.execute(text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'market_data'
                ORDER BY table_name;
            """))
            market_data_tables = [row[0] for row in result.fetchall()]

            logger.info(f"market_data schema tables: {market_data_tables}")

            # Check monitoring schema
            result = session.execute(text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'monitoring'
                ORDER BY table_name;
            """))
            monitoring_tables = [row[0] for row in result.fetchall()]

            logger.info(f"monitoring schema tables: {monitoring_tables}")

            # Check for hypertables
            result = session.execute(text("""
                SELECT hypertable_name, hypertable_schema
                FROM timescaledb_information.hypertables
                ORDER BY hypertable_name;
            """))
            hypertables = result.fetchall()

            logger.info(f"\nTimescaleDB hypertables:")
            for ht in hypertables:
                logger.info(f"  - {ht[1]}.{ht[0]}")

        logger.info("\n" + "=" * 80)
        logger.info("✅ DATABASE INITIALIZATION COMPLETE")
        logger.info("=" * 80)

        logger.info("\nNext steps:")
        logger.info("1. Run historical backfill:")
        logger.info("   docker exec trading_worker python -m flows.data_ingestion")
        logger.info("\n2. Or use Prefect CLI:")
        logger.info("   prefect deployment run historical-backfill/nifty50")

        return 0

    except Exception as e:
        logger.error(f"\n❌ Database initialization failed: {e}", exc_info=True)
        return 1

    finally:
        from lib.database import close_database
        close_database()


if __name__ == "__main__":
    sys.exit(main())
