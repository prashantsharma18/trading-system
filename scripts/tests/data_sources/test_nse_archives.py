#!/usr/bin/env python3
"""
Test NSE Archives approach - fetch stock lists from public CSVs.

This is a different approach from direct API calls.
NSE archives.nseindia.com provides public CSV files.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
import requests
import pandas as pd

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_equity_list():
    """Test fetching full equity list from NSE archives."""
    logger.info("=" * 80)
    logger.info("TEST 1: Fetch Equity List from NSE Archives")
    logger.info("=" * 80)

    url = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"

    try:
        logger.info(f"Fetching: {url}")
        df = pd.read_csv(url)

        logger.info(f"✅ SUCCESS: Fetched {len(df)} stocks")
        logger.info(f"Columns: {df.columns.tolist()}")
        logger.info(f"\nFirst 10 stocks:")
        print(df[['SYMBOL', 'NAME OF COMPANY', ' SERIES']].head(10))

        return True

    except Exception as e:
        logger.error(f"❌ FAILED: {e}")
        return False


def test_nifty50_list():
    """Test fetching Nifty 50 list."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 2: Fetch Nifty 50 List")
    logger.info("=" * 80)

    url = "https://archives.nseindia.com/content/indices/ind_nifty50list.csv"

    try:
        logger.info(f"Fetching: {url}")
        df = pd.read_csv(url)

        logger.info(f"✅ SUCCESS: Fetched {len(df)} stocks")
        logger.info(f"Columns: {df.columns.tolist()}")
        logger.info(f"\nNifty 50 stocks:")
        print(df[['Symbol', 'Company Name']].head(15))

        return True

    except Exception as e:
        logger.error(f"❌ FAILED: {e}")
        return False


def test_nifty100_list():
    """Test fetching Nifty 100 list."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 3: Fetch Nifty 100 List")
    logger.info("=" * 80)

    url = "https://archives.nseindia.com/content/indices/ind_nifty100list.csv"

    try:
        logger.info(f"Fetching: {url}")
        df = pd.read_csv(url)

        logger.info(f"✅ SUCCESS: Fetched {len(df)} stocks")
        logger.info(f"Columns: {df.columns.tolist()}")

        # Get symbols
        symbols = df['Symbol'].tolist()
        logger.info(f"\nFirst 20 symbols: {symbols[:20]}")

        return True

    except Exception as e:
        logger.error(f"❌ FAILED: {e}")
        return False


def test_combined_approach():
    """Test combined approach: NSE archives for symbols + yfinance for data."""
    logger.info("\n" + "=" * 80)
    logger.info("TEST 4: Combined Approach (Archives + yfinance)")
    logger.info("=" * 80)

    try:
        # Step 1: Get symbols from archives
        logger.info("Step 1: Fetching Nifty 50 symbols...")
        url = "https://archives.nseindia.com/content/indices/ind_nifty50list.csv"
        df_symbols = pd.read_csv(url)
        symbols = df_symbols['Symbol'].tolist()[:5]  # Test with 5 stocks

        logger.info(f"✅ Got {len(symbols)} symbols: {symbols}")

        # Step 2: Fetch data using yfinance
        logger.info("\nStep 2: Fetching price data using yfinance...")

        import yfinance as yf
        from datetime import datetime, timedelta

        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)

        results = {}
        for symbol in symbols:
            yahoo_symbol = f"{symbol}.NS"
            logger.info(f"  Fetching {yahoo_symbol}...")

            try:
                ticker = yf.Ticker(yahoo_symbol)
                df_price = ticker.history(start=start_date, end=end_date)

                if not df_price.empty:
                    logger.info(f"    ✅ Got {len(df_price)} rows")
                    results[symbol] = df_price
                else:
                    logger.warning(f"    ⚠️  No data")

            except Exception as e:
                logger.error(f"    ❌ Error: {e}")

        logger.info(f"\n✅ Successfully fetched {len(results)}/{len(symbols)} stocks")

        if len(results) > 0:
            logger.info("\nSample data (first stock):")
            first_symbol = list(results.keys())[0]
            print(results[first_symbol].head())
            return True
        else:
            return False

    except Exception as e:
        logger.error(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    logger.info("=" * 80)
    logger.info("NSE ARCHIVES + YFINANCE VALIDATION")
    logger.info("=" * 80)

    tests = [
        ("Equity List", test_equity_list),
        ("Nifty 50 List", test_nifty50_list),
        ("Nifty 100 List", test_nifty100_list),
        ("Combined Approach", test_combined_approach),
    ]

    results = {}

    for test_name, test_func in tests:
        try:
            success = test_func()
            results[test_name] = success
        except Exception as e:
            logger.error(f"❌ Test '{test_name}' crashed: {e}")
            results[test_name] = False

    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("TEST SUMMARY")
    logger.info("=" * 80)

    for test_name, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        logger.info(f"{status}: {test_name}")

    passed = sum(results.values())
    total = len(results)

    logger.info(f"\nTotal: {passed}/{total} tests passed")

    if passed >= total * 0.75:
        logger.info("\n🎉 NSE Archives approach WORKS!")
        logger.info("We can use this for production data fetching!")
    else:
        logger.warning(f"\n⚠️  {total - passed} test(s) failed.")

    return passed >= total * 0.75


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
