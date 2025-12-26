#!/usr/bin/env python3
"""
Test script to check if network/SSL is working from Docker container.
"""

import requests
import yfinance as yf
from datetime import datetime

print("Testing network connectivity from Docker container...\n")

# Test 1: Basic HTTPS connection
print("1. Testing basic HTTPS connection to Google...")
try:
    response = requests.get("https://www.google.com", timeout=5)
    print(f"   ✅ SUCCESS - Status code: {response.status_code}\n")
except Exception as e:
    print(f"   ❌ FAILED - Error: {e}\n")

# Test 2: Yahoo Finance
print("2. Testing Yahoo Finance with a US stock (AAPL)...")
try:
    ticker = yf.Ticker("AAPL")
    hist = ticker.history(start="2024-12-01", end="2024-12-20")
    if not hist.empty:
        print(f"   ✅ SUCCESS - Got {len(hist)} rows for AAPL")
        print(f"   Latest close: ${hist['Close'].iloc[-1]:.2f}\n")
    else:
        print(f"   ❌ No data returned\n")
except Exception as e:
    print(f"   ❌ FAILED - Error: {e}\n")

# Test 3: NSE website
print("3. Testing NSE website connection...")
try:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    response = requests.get("https://www.nseindia.com", headers=headers, timeout=10)
    print(f"   ✅ SUCCESS - Status code: {response.status_code}\n")
except Exception as e:
    print(f"   ❌ FAILED - Error: {e}\n")

print("="*60)
print("Network test complete")
print("="*60)
