#!/usr/bin/env python3
"""
Test NSE data access using their API endpoints.
NSE has been changing their website structure frequently.
"""

import requests
import urllib3
from datetime import datetime

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Initialize session
session = requests.Session()

# NSE requires headers to look like a browser
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

session.headers.update(headers)

print("=" * 80)
print("Testing NSE Data Access Methods")
print("=" * 80)

# Method 1: Try to access NSE homepage first (to get cookies)
print("\n1. Accessing NSE homepage to establish session...")
try:
    response = session.get("https://www.nseindia.com", timeout=10, verify=False)
    print(f"   Status: {response.status_code}")
    print(f"   Cookies: {len(session.cookies)} cookies set")
    if response.status_code == 200:
        print("   ✅ SUCCESS")
    else:
        print(f"   ❌ FAILED")
except Exception as e:
    print(f"   ❌ ERROR: {e}")

# Method 2: Try modern NSE API for equity list
print("\n2. Testing NSE Equity List API...")
try:
    url = "https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O"
    response = session.get(url, timeout=10, verify=False)
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"   ✅ SUCCESS - Got {len(data.get('data', []))} securities")
    else:
        print(f"   ❌ FAILED - Status {response.status_code}")
except Exception as e:
    print(f"   ❌ ERROR: {e}")

# Method 3: Try bhavcopy download with different URL formats
print("\n3. Testing Bhavcopy Download (trying different formats)...")

# Test dates
test_dates = [
    datetime(2024, 11, 29),
    datetime(2024, 12, 6),
]

bhavcopy_urls = [
    # Format 1: Archives server
    lambda d: f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/{d.strftime('%b').upper()}/cm{d.strftime('%d%b%Y').upper()}bhav.csv.zip",
    # Format 2: New reports API
    lambda d: f"https://www.nseindia.com/api/reports?archives=%5B%7B%22name%22%3A%22CM%20-%20Bhavcopy(csv)%22%2C%22type%22%3A%22archives%22%2C%22category%22%3A%22capital-market%22%2C%22section%22%3A%22equities%22%7D%5D&date={d.strftime('%d-%b-%Y')}&type=equity&mode=single",
]

for date in test_dates:
    print(f"\n   Testing date: {date.strftime('%Y-%m-%d')}")
    for i, url_func in enumerate(bhavcopy_urls, 1):
        url = url_func(date)
        print(f"      Format {i}: {url[:100]}...")
        try:
            response = session.get(url, timeout=10, verify=False)
            print(f"         Status: {response.status_code}, Size: {len(response.content)} bytes")
            if response.status_code == 200 and len(response.content) > 1000:
                print(f"         ✅ SUCCESS!")
                break
        except Exception as e:
            print(f"         ❌ ERROR: {e}")

print("\n" + "=" * 80)
print("Test Complete")
print("=" * 80)
