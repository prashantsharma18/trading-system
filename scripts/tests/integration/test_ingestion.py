#!/usr/bin/env python3
"""
Test script for data ingestion pipeline.

This script demonstrates how to use the data ingestion modules
and runs a simple test with recent data.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.config import get_settings
from lib.database import init_database
from lib.data.nse_ingestion import NSEBhavCopyIngestion
from lib.data.yahoo_ingestion import YahooFinanceIngestion


def test_nse_ingestion():
    """Test NSE Bhav Copy ingestion"""
    print("\n" + "="*60)
    print("Testing NSE Bhav Copy Ingestion")
    print("="*60 + "\n")

    # Fetch data for last 3 trading days (use Dec 2024, not 2025!)
    end_date = datetime(2024, 12, 20)  # Friday, Dec 20, 2024
    start_date = datetime(2024, 12, 18)  # Wednesday, Dec 18, 2024

    print(f"Fetching NSE data from {start_date.date()} to {end_date.date()}\n")

    ingestion = NSEBhavCopyIngestion()
    result = ingestion.ingest(start_date, end_date)

    print("\n" + "-"*60)
    print("NSE Ingestion Result:")
    print("-"*60)
    print(f"  Source: {result.source}")
    print(f"  Success: {result.success}")
    print(f"  Rows Ingested: {result.rows_ingested}")
    print(f"  Rows Failed: {result.rows_failed}")
    print(f"  Duration: {result.duration_seconds:.2f} seconds")
    print(f"  Success Rate: {result.success_rate:.2f}%")

    if result.error_message:
        print(f"  Error: {result.error_message}")

    return result


def test_yahoo_ingestion():
    """Test Yahoo Finance ingestion"""
    print("\n" + "="*60)
    print("Testing Yahoo Finance Ingestion")
    print("="*60 + "\n")

    # Fetch data for last 7 days (use Dec 2024)
    end_date = datetime(2024, 12, 20)
    start_date = datetime(2024, 12, 13)

    print(f"Fetching Yahoo Finance data from {start_date.date()} to {end_date.date()}\n")
    print("Assets: USD/INR, Gold, Crude Oil, S&P 500, Nifty 50, VIX\n")

    ingestion = YahooFinanceIngestion()
    result = ingestion.ingest(start_date, end_date)

    print("\n" + "-"*60)
    print("Yahoo Finance Ingestion Result:")
    print("-"*60)
    print(f"  Source: {result.source}")
    print(f"  Success: {result.success}")
    print(f"  Rows Ingested: {result.rows_ingested}")
    print(f"  Rows Failed: {result.rows_failed}")
    print(f"  Duration: {result.duration_seconds:.2f} seconds")
    print(f"  Success Rate: {result.success_rate:.2f}%")

    if result.error_message:
        print(f"  Error: {result.error_message}")

    return result


def verify_database_data():
    """Verify data was loaded to database"""
    print("\n" + "="*60)
    print("Verifying Database Data")
    print("="*60 + "\n")

    from lib.database import db, text

    try:
        with db.get_session() as session:
            # Check NSE data count
            nse_query = text("""
                SELECT COUNT(*) as count,
                       MIN(time) as min_date,
                       MAX(time) as max_date,
                       COUNT(DISTINCT symbol) as symbols
                FROM raw_data.ohlcv
            """)
            nse_result = session.execute(nse_query).fetchone()

            print("NSE OHLCV Data:")
            print(f"  Total Rows: {nse_result[0]:,}")
            print(f"  Date Range: {nse_result[1]} to {nse_result[2]}")
            print(f"  Unique Symbols: {nse_result[3]}")

            # Check cross-asset data count
            cross_query = text("""
                SELECT COUNT(*) as count,
                       MIN(time) as min_date,
                       MAX(time) as max_date,
                       COUNT(DISTINCT asset) as assets
                FROM raw_data.cross_asset
            """)
            cross_result = session.execute(cross_query).fetchone()

            print("\nCross-Asset Data:")
            print(f"  Total Rows: {cross_result[0]:,}")
            print(f"  Date Range: {cross_result[1]} to {cross_result[2]}")
            print(f"  Unique Assets: {cross_result[3]}")

            # Sample NSE data
            sample_query = text("""
                SELECT symbol, time, open, high, low, close, volume
                FROM raw_data.ohlcv
                ORDER BY time DESC, volume DESC
                LIMIT 5
            """)
            sample_results = session.execute(sample_query).fetchall()

            print("\nSample NSE Data (Latest 5 rows by volume):")
            print("-" * 100)
            print(f"{'Symbol':<12} {'Date':<12} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>12}")
            print("-" * 100)

            for row in sample_results:
                symbol, time, open_p, high, low, close, volume = row
                print(f"{symbol:<12} {str(time.date()):<12} {open_p:>10.2f} {high:>10.2f} {low:>10.2f} {close:>10.2f} {volume:>12,}")

            print("\n" + "="*60)

    except Exception as e:
        print(f"Error verifying database data: {e}")


def main():
    """Main test function"""
    print("\n" + "="*60)
    print("Data Ingestion Pipeline Test")
    print("="*60)

    # Initialize database
    print("\nInitializing database connection...")
    settings = get_settings()
    init_database()
    print(f"Connected to: {settings.environment} environment")

    try:
        # Test NSE ingestion
        nse_result = test_nse_ingestion()

        # Test Yahoo Finance ingestion
        yahoo_result = test_yahoo_ingestion()

        # Verify database data
        verify_database_data()

        # Summary
        print("\n" + "="*60)
        print("Test Summary")
        print("="*60)
        print(f"  NSE Ingestion: {'✅ SUCCESS' if nse_result.success else '❌ FAILED'}")
        print(f"  Yahoo Ingestion: {'✅ SUCCESS' if yahoo_result.success else '❌ FAILED'}")
        print(f"  Total Rows Ingested: {nse_result.rows_ingested + yahoo_result.rows_ingested:,}")
        print("="*60 + "\n")

        if nse_result.success and yahoo_result.success:
            print("🎉 All tests passed! Data ingestion pipeline is working.\n")
            return 0
        else:
            print("⚠️ Some tests failed. Check logs for details.\n")
            return 1

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}\n")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
