"""
Test script to verify NSE batch processing performance improvements.

This script compares:
1. Old sequential method: fetch_historical_data() per ticker
2. New batch method: fetch_historical_data_batch() for all tickers

Expected improvement: ~100-400x faster
"""

import time
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from lib.data_sources.nse_data_fetcher import NSEDataFetcher


def test_sequential_fetch(symbols, start_date, end_date):
    """Test the old sequential method (slow)."""
    print(f"\n{'='*80}")
    print(f"TEST 1: Sequential Fetch (OLD METHOD - SLOW)")
    print(f"{'='*80}")

    fetcher = NSEDataFetcher(rate_limit_delay=0.5)  # Use 0.5s to speed up test

    start_time = time.time()

    results = {}
    for i, symbol in enumerate(symbols, 1):
        print(f"  Fetching {i}/{len(symbols)}: {symbol}")
        df = fetcher.fetch_historical_data(symbol, start_date, end_date)
        if df is not None:
            results[symbol] = df

    elapsed = time.time() - start_time

    print(f"\n✅ Sequential fetch completed:")
    print(f"   - Symbols fetched: {len(results)}/{len(symbols)}")
    print(f"   - Time taken: {elapsed:.2f} seconds")
    print(f"   - Time per symbol: {elapsed/len(symbols):.2f} seconds")

    return results, elapsed


def test_batch_fetch(symbols, start_date, end_date):
    """Test the new batch method (fast)."""
    print(f"\n{'='*80}")
    print(f"TEST 2: Batch Fetch (NEW METHOD - FAST)")
    print(f"{'='*80}")

    fetcher = NSEDataFetcher(
        rate_limit_delay=0.5,  # Use 0.5s to speed up test
        cache_dir="/tmp/nse_cache_test"
    )

    start_time = time.time()

    results = fetcher.fetch_historical_data_batch(symbols, start_date, end_date)

    elapsed = time.time() - start_time

    print(f"\n✅ Batch fetch completed:")
    print(f"   - Symbols fetched: {len(results)}/{len(symbols)}")
    print(f"   - Time taken: {elapsed:.2f} seconds")
    print(f"   - Time per symbol: {elapsed/len(symbols):.2f} seconds")

    return results, elapsed


def main():
    """Run performance comparison test."""
    print("\n" + "="*80)
    print("NSE DATA FETCHER - PERFORMANCE COMPARISON TEST")
    print("="*80)

    # Test parameters
    # Use 1 year of data for realistic production testing
    end_date = datetime.now() - timedelta(days=1)
    start_date = end_date - timedelta(days=365)  # 1 year = ~250 trading days

    # Fetch Nifty 50 symbols
    print("\nFetching Nifty 50 symbols...")
    fetcher_temp = NSEDataFetcher()
    test_symbols = fetcher_temp.get_nifty50_symbols()

    if not test_symbols:
        print("❌ Failed to fetch Nifty 50 symbols. Using fallback list.")
        test_symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK']

    print(f"\nTest Configuration:")
    print(f"  - Date range: {start_date.date()} to {end_date.date()}")
    print(f"  - Trading days: ~250 days (1 year)")
    print(f"  - Symbols: {len(test_symbols)} (Nifty 50)")
    print(f"  - Rate limit: 0.5 seconds (faster than production for testing)")

    # Ask user which test to run
    print(f"\nChoose test mode:")
    print(f"  1. Sequential only (old method)")
    print(f"  2. Batch only (new method) - RECOMMENDED")
    print(f"  3. Both (comparison) - WARNING: Sequential test will be slow!")

    choice = input("\nEnter choice (1/2/3, default=2): ").strip() or "2"

    seq_results = None
    batch_results = None
    seq_time = None
    batch_time = None

    if choice in ["1", "3"]:
        seq_results, seq_time = test_sequential_fetch(test_symbols, start_date, end_date)

    if choice in ["2", "3"]:
        batch_results, batch_time = test_batch_fetch(test_symbols, start_date, end_date)

    # Print comparison
    if seq_time and batch_time:
        print(f"\n{'='*80}")
        print(f"PERFORMANCE COMPARISON")
        print(f"{'='*80}")
        print(f"Sequential method: {seq_time:.2f} seconds")
        print(f"Batch method:      {batch_time:.2f} seconds")
        print(f"Speedup:           {seq_time/batch_time:.1f}x faster")
        print(f"Time saved:        {seq_time - batch_time:.2f} seconds")

        # Extrapolate to larger production use case (400 symbols × 2 years)
        num_production_symbols = 400
        num_production_days = 500  # ~2 years
        test_days = 250  # 1 year in this test

        seq_production = seq_time * (num_production_symbols / len(test_symbols)) * (num_production_days / test_days)
        batch_production = batch_time * (num_production_symbols / len(test_symbols)) * (num_production_days / test_days)

        print(f"\n{'='*80}")
        print(f"EXTRAPOLATION TO LARGER PRODUCTION (400 symbols × 2 years)")
        print(f"{'='*80}")
        print(f"Sequential method: {seq_production/60:.1f} minutes ({seq_production/3600:.1f} hours)")
        print(f"Batch method:      {batch_production/60:.1f} minutes")
        print(f"Time saved:        {(seq_production - batch_production)/60:.1f} minutes ({(seq_production - batch_production)/3600:.1f} hours)")

    # Verify data integrity
    if batch_results:
        print(f"\n{'='*80}")
        print(f"DATA INTEGRITY CHECK")
        print(f"{'='*80}")

        successful = len(batch_results)
        total = len(test_symbols)
        print(f"  Successfully fetched: {successful}/{total} symbols ({successful/total*100:.1f}%)")

        # Show sample of first 5 symbols
        print(f"\n  Sample data (first 5 symbols):")
        for symbol in list(batch_results.keys())[:5]:
            df = batch_results[symbol]
            print(f"    {symbol}: {len(df)} rows")
            if len(df) > 0:
                print(f"      - Date range: {df['time'].min()} to {df['time'].max()}")
                print(f"      - Sample close price: {df['close'][0]:.2f}")

        # Show any failed symbols
        failed = set(test_symbols) - set(batch_results.keys())
        if failed:
            print(f"\n  ❌ Failed symbols ({len(failed)}):")
            for symbol in list(failed)[:10]:  # Show first 10 failed
                print(f"    - {symbol}")
            if len(failed) > 10:
                print(f"    ... and {len(failed) - 10} more")

    print(f"\n{'='*80}")
    print(f"TEST COMPLETE!")
    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
