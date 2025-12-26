#!/usr/bin/env python3
"""
Direct test of NSE archives server from Docker container.
"""

import requests
import urllib3

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Test NSE archives server - try multiple dates
urls_to_try = [
    "https://nsearchives.nseindia.com/content/historical/EQUITIES/2024/DEC/cm06DEC2024bhav.csv.zip",  # Dec 6, 2024 (Friday)
    "https://nsearchives.nseindia.com/content/historical/EQUITIES/2024/NOV/cm29NOV2024bhav.csv.zip",  # Nov 29, 2024 (Friday)
    "https://nsearchives.nseindia.com/content/historical/EQUITIES/2024/NOV/cm28NOV2024bhav.csv.zip",  # Nov 28, 2024 (Thursday)
]

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

success_count = 0

for url in urls_to_try:
    print(f"\nTesting URL: {url}")
    print("-" * 80)

    try:
        print("Attempting download with verify=False...")
        response = requests.get(url, headers=headers, timeout=15, verify=False)

        print(f"Status Code: {response.status_code}")
        print(f"Content Length: {len(response.content)} bytes")
        print(f"Content Type: {response.headers.get('Content-Type', 'N/A')}")

        if response.status_code == 200:
            print("✅ SUCCESS! Downloaded NSE Bhav Copy")
            print(f"File size: {len(response.content):,} bytes")
            success_count += 1
            break  # Stop after first success
        else:
            print(f"❌ FAILED with status {response.status_code}")

    except Exception as e:
        print(f"❌ ERROR: {type(e).__name__}: {e}")

print("\n" + "=" * 80)
if success_count > 0:
    print("✅ NSE archives server is accessible from Docker container!")
else:
    print("❌ Could not download from NSE archives server (all dates returned 404 or error)")
