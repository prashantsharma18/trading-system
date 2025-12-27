"""
NSE (National Stock Exchange) data fetcher.

This module handles fetching historical OHLCV data from NSE India's website
with proper headers, session management, and rate limiting.

Key techniques:
- Browser-like headers to avoid blocking
- Session management for cookie persistence
- Rate limiting to respect NSE's restrictions
- Retry logic with exponential backoff
"""

import logging
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict
import random

import requests
import polars as pl
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class NSEFetcher:
    """
    Fetch historical equity data from NSE India.

    Uses session management and browser-like headers to successfully
    access NSE's public APIs.
    """

    # NSE base URLs
    BASE_URL = "https://www.nseindia.com"
    API_BASE = "https://www.nseindia.com/api"

    # Browser-like headers (critical for NSE to accept requests)
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "DNT": "1",
        "Pragma": "no-cache",
        "Cache-Control": "no-cache"
    }

    # Headers for API requests (after session is established)
    API_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "DNT": "1",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.nseindia.com/get-quotes/equity",
    }

    def __init__(self, rate_limit_delay: float = 1.0):
        """
        Initialize NSE fetcher.

        Args:
            rate_limit_delay: Seconds to wait between requests (default: 1.0)
        """
        self.rate_limit_delay = rate_limit_delay
        self.session: Optional[requests.Session] = None
        self.last_request_time: float = 0.0

        logger.info("NSE Fetcher initialized")

    def _create_session(self) -> requests.Session:
        """
        Create a requests session with retry logic.

        Returns:
            Configured requests.Session
        """
        session = requests.Session()

        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        return session

    def _initialize_session(self) -> bool:
        """
        Initialize session by visiting NSE homepage to get cookies.

        This is critical - NSE requires cookies from homepage visit
        before accepting API requests.

        Returns:
            True if successful
        """
        logger.info("Initializing NSE session...")

        try:
            # Create new session
            self.session = self._create_session()

            # Step 1: Visit homepage to get initial cookies
            logger.debug("Step 1: Visiting NSE homepage")
            response = self.session.get(
                self.BASE_URL,
                headers=self.HEADERS,
                timeout=10
            )
            response.raise_for_status()

            # Small delay
            time.sleep(0.5)

            # Step 2: Visit a common page to establish full session
            logger.debug("Step 2: Visiting market data page")
            response = self.session.get(
                f"{self.BASE_URL}/market-data",
                headers=self.HEADERS,
                timeout=10
            )
            response.raise_for_status()

            logger.info("✅ NSE session initialized successfully")
            logger.debug(f"Session cookies: {len(self.session.cookies)} cookies set")

            return True

        except Exception as e:
            logger.error(f"Failed to initialize NSE session: {e}")
            self.session = None
            return False

    def _rate_limit(self):
        """Apply rate limiting between requests."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.rate_limit_delay:
            sleep_time = self.rate_limit_delay - time_since_last
            # Add small random jitter to avoid pattern detection
            sleep_time += random.uniform(0, 0.3)
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def fetch_equity_history(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        series: str = "EQ"
    ) -> Optional[pl.DataFrame]:
        """
        Fetch historical OHLCV data for an equity symbol.

        Args:
            symbol: Stock symbol (e.g., "RELIANCE", "TCS")
            start_date: Start date for historical data
            end_date: End date for historical data
            series: Trading series (default: "EQ" for equity)

        Returns:
            Polars DataFrame with OHLCV data, or None if failed
        """
        logger.info(f"Fetching {symbol} data from {start_date.date()} to {end_date.date()}")

        # Initialize session if not already done
        if self.session is None:
            if not self._initialize_session():
                logger.error("Cannot fetch data without valid session")
                return None

        # Apply rate limiting
        self._rate_limit()

        # Format dates as DD-MM-YYYY (NSE format)
        start_str = start_date.strftime("%d-%m-%Y")
        end_str = end_date.strftime("%d-%m-%Y")

        # Build API URL
        url = (
            f"{self.API_BASE}/historical/cm/equity"
            f"?symbol={symbol}"
            f'&series=["{series}"]'
            f"&from={start_str}"
            f"&to={end_str}"
        )

        logger.debug(f"API URL: {url}")

        try:
            # Make request with API headers (includes referer)
            response = self.session.get(
                url,
                headers=self.API_HEADERS,
                timeout=10
            )

            response.raise_for_status()

            # Parse JSON response
            data = response.json()

            # Check if data exists
            if "data" not in data or not data["data"]:
                logger.warning(f"No data returned for {symbol}")
                return None

            # Convert to DataFrame
            df = self._parse_nse_response(data["data"], symbol)

            logger.info(f"✅ Fetched {len(df)} rows for {symbol}")

            return df

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                logger.error(f"Unauthorized (401) - session may have expired")
                # Try reinitializing session
                self.session = None
                logger.info("Session cleared, will reinitialize on next request")
            else:
                logger.error(f"HTTP error fetching {symbol}: {e}")
            return None

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error fetching {symbol}: {e}")
            return None

        except Exception as e:
            logger.error(f"Unexpected error fetching {symbol}: {e}")
            return None

    def _parse_nse_response(self, data: List[Dict], symbol: str) -> pl.DataFrame:
        """
        Parse NSE API response into Polars DataFrame.

        NSE response format:
        [
            {
                "CH_TIMESTAMP": "01-JAN-2023",
                "CH_SYMBOL": "RELIANCE",
                "CH_SERIES": "EQ",
                "CH_OPENING_PRICE": 2500.0,
                "CH_TRADE_HIGH_PRICE": 2550.0,
                "CH_TRADE_LOW_PRICE": 2490.0,
                "CH_CLOSING_PRICE": 2520.0,
                "CH_TOT_TRADED_QTY": 5000000,
                "CH_TOT_TRADED_VAL": 12600000000,
                "VWAP": 2520.0,
                "mTIMESTAMP": "01-JAN-2023"
            },
            ...
        ]

        Args:
            data: List of dictionaries from NSE API
            symbol: Stock symbol for validation

        Returns:
            Polars DataFrame with standardized columns
        """
        # Extract relevant fields
        parsed_data = []

        for row in data:
            try:
                # Parse date (DD-MMM-YYYY format)
                date_str = row.get("CH_TIMESTAMP") or row.get("mTIMESTAMP")
                date_obj = datetime.strptime(date_str, "%d-%b-%Y")

                parsed_row = {
                    "time": date_obj,
                    "symbol": symbol,
                    "open": float(row.get("CH_OPENING_PRICE", 0)),
                    "high": float(row.get("CH_TRADE_HIGH_PRICE", 0)),
                    "low": float(row.get("CH_TRADE_LOW_PRICE", 0)),
                    "close": float(row.get("CH_CLOSING_PRICE", 0)),
                    "volume": int(row.get("CH_TOT_TRADED_QTY", 0)),
                    "delivery_volume": int(row.get("CH_TOT_TRADED_QTY", 0)) // 2  # Estimate
                }

                parsed_data.append(parsed_row)

            except Exception as e:
                logger.warning(f"Error parsing row: {e}")
                continue

        # Create DataFrame
        df = pl.DataFrame(parsed_data)

        # Sort by date
        df = df.sort("time")

        return df

    def fetch_multiple_symbols(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        series: str = "EQ"
    ) -> Dict[str, pl.DataFrame]:
        """
        Fetch historical data for multiple symbols.

        Args:
            symbols: List of stock symbols
            start_date: Start date
            end_date: End date
            series: Trading series (default: "EQ")

        Returns:
            Dictionary mapping symbol -> DataFrame
        """
        logger.info(f"Fetching data for {len(symbols)} symbols")

        results = {}

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Progress: {i}/{len(symbols)} - {symbol}")

            df = self.fetch_equity_history(symbol, start_date, end_date, series)

            if df is not None:
                results[symbol] = df
            else:
                logger.warning(f"Failed to fetch data for {symbol}")

            # Extra delay between symbols
            if i < len(symbols):
                time.sleep(self.rate_limit_delay)

        logger.info(f"✅ Successfully fetched {len(results)}/{len(symbols)} symbols")

        return results

    def close(self):
        """Close the session."""
        if self.session:
            self.session.close()
            self.session = None
            logger.info("NSE session closed")
