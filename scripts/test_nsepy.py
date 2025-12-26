#!/usr/bin/env python3
"""
Test nsepy library for fetching NSE data.
"""

from datetime import datetime, timedelta
from nsepy import get_history
from nsepy.history import get_price_list
import pandas as pd

print("=" * 80)
print("Testing nsepy Library")
print("=" * 80)

# Test 1: Get history for a single stock
print("\n1. Testing single stock (SBIN - State Bank of India)...")
try:
    start = datetime(2024, 11, 25)
    end = datetime(2024, 11, 29)

    data = get_history(
        symbol="SBIN",
        start=start,
        end=end
    )

    print(f"   Rows fetched: {len(data)}")
    if len(data) > 0:
        print(f"   ✅ SUCCESS")
        print(f"\n   Sample data:")
        print(data.head())
    else:
        print(f"   ❌ No data returned")

except Exception as e:
    print(f"   ❌ ERROR: {type(e).__name__}: {e}")

# Test 2: Get entire bhavcopy (all stocks for a day)
print("\n2. Testing full bhavcopy (all stocks for Nov 29, 2024)...")
try:
    date = datetime(2024, 11, 29)

    # get_price_list gets all stocks for a day
    data = get_price_list(dt=date)

    print(f"   Rows fetched: {len(data)}")
    if len(data) > 0:
        print(f"   ✅ SUCCESS - Got {len(data)} stocks")
        print(f"\n   Sample data (first 5 stocks):")
        print(data.head())
    else:
        print(f"   ❌ No data returned")

except Exception as e:
    print(f"   ❌ ERROR: {type(e).__name__}: {e}")

print("\n" + "=" * 80)
print("Test Complete")
print("=" * 80)
