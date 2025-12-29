#!/usr/bin/env python3
"""
Nifty 500 Historical Backfill - 2 Years
Backfills OHLCV data for all Nifty 500 stocks for the last 2 years.

Usage:
    python scripts/backfill/backfill_nifty500_2years.py

This script uses the optimized ingest_equity_data_task for fast batch fetching.
"""

import sys
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flows.data_ingestion import historical_backfill_flow
from lib.data_sources.nse_data_fetcher import NSEDataFetcher

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Run Nifty 500 backfill for 2 years."""

    print("=" * 80)
    print("NIFTY 500 HISTORICAL BACKFILL - 2 YEARS")
    print("=" * 80)
    print()

    # Calculate date range (2 years from today)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=730)  # 2 years = ~730 days

    # Format dates
    start_date_str = start_date.strftime("%Y-%m-%d")
    end_date_str = end_date.strftime("%Y-%m-%d")

    print(f"Date range: {start_date_str} to {end_date_str}")
    print(f"Trading days expected: ~504 days")
    print()

    # Fetch Nifty 500 symbols first to show count
    logger.info("Fetching Nifty 500 symbols...")
    fetcher = NSEDataFetcher()

    try:
        symbols = fetcher.get_nifty500_symbols()
        symbol_count = len(symbols)

        print(f"✅ Found {symbol_count} symbols in Nifty 500")
        print()
        print("Sample symbols:", ", ".join(symbols[:10]), "...")
        print()

    except Exception as e:
        logger.error(f"Failed to fetch Nifty 500 symbols: {e}")
        logger.info("Will proceed anyway - flow will fetch symbols internally")
        symbol_count = 500  # Expected count
        print(f"Expected: ~{symbol_count} symbols in Nifty 500")
        print()

    # Estimate data points
    expected_trading_days = 504
    expected_data_points = symbol_count * expected_trading_days

    print("Data Estimates:")
    print(f"  - Symbols: {symbol_count}")
    print(f"  - Trading days: ~{expected_trading_days}")
    print(f"  - Total data points: ~{expected_data_points:,}")
    print()

    # Optimization settings
    use_batch_fetch = True
    use_yahoo_fallback = True
    cache_dir = "/tmp/nse_cache"

    print("Optimization Settings:")
    print(f"  - Batch fetch: {use_batch_fetch} (fetches entire Bhav Copy per day)")
    print(f"  - Yahoo fallback: {use_yahoo_fallback} (backup for missing NSE data)")
    print(f"  - Caching: {cache_dir} (speeds up retries)")
    print()

    # Estimate time
    # With batch fetch: ~1-2 seconds per day for 500 stocks
    # 504 days * 2 seconds = ~1,008 seconds = ~17 minutes
    # With Yahoo fallback and processing: ~30-60 minutes total
    print("Estimated Time:")
    print("  - With batch fetch + caching: 30-60 minutes")
    print("  - Without optimizations: 3-4 hours")
    print()

    # Confirm
    print("⚠️  This will download and process ~250,000 data points")
    print()
    response = input("Continue with backfill? (yes/no): ").strip().lower()

    if response != "yes":
        print("Backfill cancelled.")
        return

    print()
    print("=" * 80)
    print("STARTING BACKFILL")
    print("=" * 80)
    print()

    try:
        # Run the optimized backfill flow
        # Uses ingest_equity_data_task which is much faster
        result = historical_backfill_flow(
            start_date=start_date_str,
            end_date=end_date_str,
            symbol_list="nifty500",  # Will use NSEDataFetcher.get_nifty500_symbols()
            use_yahoo_fallback=use_yahoo_fallback,
            use_batch_fetch=use_batch_fetch,
            cache_dir=cache_dir
        )

        print()
        print("=" * 80)
        print("✅ BACKFILL COMPLETE")
        print("=" * 80)
        print()
        print(f"Rows ingested: {result.rows_ingested:,}")
        print(f"Rows failed: {result.rows_failed:,}")
        print(f"Success rate: {result.success_rate:.2f}%")
        print(f"Duration: {result.duration_seconds:.2f}s ({result.duration_seconds/60:.2f} minutes)")
        print()

        # Calculate coverage
        actual_symbols = result.rows_ingested // expected_trading_days if result.rows_ingested else 0
        coverage_pct = (actual_symbols / symbol_count * 100) if symbol_count else 0

        print("Coverage Analysis:")
        print(f"  - Expected symbols: {symbol_count}")
        print(f"  - Symbols with data: ~{actual_symbols}")
        print(f"  - Coverage: ~{coverage_pct:.1f}%")
        print()

        if coverage_pct < 80:
            print("⚠️  WARNING: Coverage is below 80%")
            print("   Some Nifty 500 stocks may have incomplete data")
            print("   This is normal - some stocks may have been added recently")
            print()

        print("Next Steps:")
        print("1. Verify data in database:")
        print("   SELECT COUNT(*) FROM market_data.daily_ohlcv;")
        print()
        print("2. Check date range:")
        print("   SELECT MIN(date), MAX(date) FROM market_data.daily_ohlcv;")
        print()
        print("3. Check symbol count:")
        print("   SELECT COUNT(DISTINCT symbol) FROM market_data.daily_ohlcv;")
        print()
        print("4. Proceed to Phase 1: Nifty 100 training test")
        print()

    except Exception as e:
        logger.error(f"Backfill failed: {e}", exc_info=True)
        print()
        print("=" * 80)
        print("❌ BACKFILL FAILED")
        print("=" * 80)
        print()
        print(f"Error: {e}")
        print()
        print("Troubleshooting:")
        print("1. Check if database is running: docker-compose ps")
        print("2. Check database logs: docker logs trading_postgres")
        print("3. Verify network connectivity")
        print("4. Try running with smaller date range first (e.g., 1 month)")
        print()
        sys.exit(1)


if __name__ == "__main__":
    main()
