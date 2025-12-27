#!/usr/bin/env python3
"""
Test data ingestion pipeline end-to-end.

Tests:
1. Database schema initialization
2. Fetching data from NSE and Yahoo
3. Data validation
4. Loading to database
5. Querying loaded data
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.database import init_database, db
from lib.models.market_data import init_market_data_schema
from lib.data.equity_ingestion import EquityDataIngestion
from sqlalchemy import text

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_database_init():
    """Test 1: Initialize database schema."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 1: Database Schema Initialization")
    logger.info("=" * 80)

    try:
        init_database()
        init_market_data_schema(db.engine)
        logger.info("✅ Database schema initialized successfully")
        return True
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        return False


def test_data_fetching():
    """Test 2: Fetch data from NSE and Yahoo."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 2: Data Fetching")
    logger.info("=" * 80)

    try:
        # Test with 3 symbols for last 5 trading days
        symbols = ["RELIANCE", "TCS", "INFY"]
        end_date = datetime.now() - timedelta(days=1)
        start_date = end_date - timedelta(days=7)  # Will get ~5 trading days

        logger.info(f"Fetching data for {symbols} from {start_date.date()} to {end_date.date()}")

        ingestion = EquityDataIngestion(use_yahoo_fallback=True)
        df = ingestion.fetch_data(start_date, end_date, symbols=symbols)

        if df.is_empty():
            logger.error("❌ No data fetched")
            return False

        logger.info(f"✅ Fetched {len(df)} rows")
        logger.info(f"Columns: {df.columns}")
        logger.info(f"\nSample data:")
        print(df.head())

        return True

    except Exception as e:
        logger.error(f"❌ Data fetching failed: {e}", exc_info=True)
        return False


def test_data_validation():
    """Test 3: Validate fetched data."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 3: Data Validation")
    logger.info("=" * 80)

    try:
        symbols = ["RELIANCE"]
        end_date = datetime.now() - timedelta(days=1)
        start_date = end_date - timedelta(days=3)

        ingestion = EquityDataIngestion(use_yahoo_fallback=True)

        # Fetch data
        df = ingestion.fetch_data(start_date, end_date, symbols=symbols)

        if df.is_empty():
            logger.warning("No data to validate")
            return True

        # Validate data
        validated_df, issues = ingestion.validate_data(df)

        logger.info(f"Original rows: {len(df)}")
        logger.info(f"Valid rows: {len(validated_df)}")
        logger.info(f"Issues found: {len(issues)}")

        if issues:
            for issue in issues:
                logger.info(f"  - {issue}")

        logger.info("✅ Data validation completed")
        return True

    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}", exc_info=True)
        return False


def test_data_loading():
    """Test 4: Load data to database."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 4: Data Loading to Database")
    logger.info("=" * 80)

    try:
        # Test with 2 symbols for 2 days
        symbols = ["RELIANCE", "TCS"]
        end_date = datetime(2024, 12, 10)  # Known good date
        start_date = datetime(2024, 12, 9)

        logger.info(f"Ingesting data for {symbols} from {start_date.date()} to {end_date.date()}")

        ingestion = EquityDataIngestion(use_yahoo_fallback=True)

        # Update symbols table
        ingestion.update_symbols_table(symbols)

        # Run full ingestion (fetch -> validate -> transform -> load)
        result = ingestion.ingest(start_date, end_date)

        logger.info(f"Success: {result.success}")
        logger.info(f"Rows ingested: {result.rows_ingested}")
        logger.info(f"Rows failed: {result.rows_failed}")
        logger.info(f"Duration: {result.duration_seconds:.2f}s")
        logger.info(f"Success rate: {result.success_rate:.2f}%")

        if result.success and result.rows_ingested > 0:
            logger.info("✅ Data loaded successfully")
            return True
        else:
            logger.error(f"❌ Data loading failed: {result.error_message}")
            return False

    except Exception as e:
        logger.error(f"❌ Data loading failed: {e}", exc_info=True)
        return False


def test_data_querying():
    """Test 5: Query loaded data from database."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 5: Querying Loaded Data")
    logger.info("=" * 80)

    try:
        with db.get_session() as session:
            # Query recent data
            query = text("""
                SELECT
                    time::date as date,
                    symbol,
                    open, high, low, close,
                    volume,
                    data_source
                FROM market_data.equity_ohlcv
                WHERE symbol IN ('RELIANCE', 'TCS', 'INFY')
                  AND time >= NOW() - INTERVAL '10 days'
                ORDER BY symbol, time DESC
                LIMIT 20
            """)

            result = session.execute(query)
            rows = result.fetchall()

            if not rows:
                logger.warning("No data found in database")
                return True

            logger.info(f"Found {len(rows)} rows in database:")
            logger.info(f"\n{'Date':<12} {'Symbol':<10} {'Open':<10} {'High':<10} {'Low':<10} {'Close':<10} {'Volume':<15} {'Source':<12}")
            logger.info("-" * 100)

            for row in rows:
                logger.info(
                    f"{str(row[0]):<12} {row[1]:<10} {row[2]:<10.2f} {row[3]:<10.2f} "
                    f"{row[4]:<10.2f} {row[5]:<10.2f} {row[6]:<15} {row[7]:<12}"
                )

            # Get row count by symbol
            count_query = text("""
                SELECT symbol, COUNT(*) as count
                FROM market_data.equity_ohlcv
                GROUP BY symbol
                ORDER BY count DESC
                LIMIT 10
            """)

            result = session.execute(count_query)
            counts = result.fetchall()

            logger.info(f"\nRow counts by symbol:")
            for symbol, count in counts:
                logger.info(f"  {symbol}: {count} rows")

        logger.info("✅ Data querying successful")
        return True

    except Exception as e:
        logger.error(f"❌ Data querying failed: {e}", exc_info=True)
        return False


def main():
    """Run all tests."""
    logger.info("\n" + "=" * 80)
    logger.info("DATA INGESTION PIPELINE TEST SUITE")
    logger.info("=" * 80)

    tests = [
        ("Database Initialization", test_database_init),
        ("Data Fetching", test_data_fetching),
        ("Data Validation", test_data_validation),
        ("Data Loading", test_data_loading),
        ("Data Querying", test_data_querying),
    ]

    results = []

    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            logger.error(f"Test '{test_name}' crashed: {e}")
            results.append((test_name, False))

    # Print summary
    logger.info("\n" + "=" * 80)
    logger.info("TEST SUMMARY")
    logger.info("=" * 80)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")

    logger.info("\n" + "=" * 80)
    logger.info(f"OVERALL: {passed}/{total} tests passed")
    logger.info("=" * 80)

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
