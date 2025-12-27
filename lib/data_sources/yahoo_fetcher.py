"""
Yahoo Finance data fetcher for Indian stocks.

Yahoo Finance is more reliable than NSE for automated data fetching.
Indian stocks are available with .NS suffix (e.g., RELIANCE.NS).
"""

import logging
import time
from datetime import datetime
from typing import List, Optional, Dict
import pandas as pd

from curl_cffi import requests as curl_requests
import polars as pl

logger = logging.getLogger(__name__)


class YahooFetcher:
    """
    Fetch historical equity data from Yahoo Finance.

    Indian NSE stocks use .NS suffix (e.g., RELIANCE.NS for Reliance Industries).
    """

    def __init__(self, rate_limit_delay: float = 0.5):
        """
        Initialize Yahoo Finance fetcher.

        Args:
            rate_limit_delay: Seconds to wait between requests (default: 0.5)
        """
        self.rate_limit_delay = rate_limit_delay
        self.last_request_time: float = 0.0

        logger.info("Yahoo Finance Fetcher initialized with curl_cffi browser impersonation")

    def _rate_limit(self):
        """Apply rate limiting between requests."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.rate_limit_delay:
            sleep_time = self.rate_limit_delay - time_since_last
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def _to_yahoo_symbol(self, symbol: str) -> str:
        """
        Convert NSE symbol to Yahoo Finance symbol.

        Args:
            symbol: NSE symbol (e.g., "RELIANCE")

        Returns:
            Yahoo symbol (e.g., "RELIANCE.NS")
        """
        # Add .NS suffix if not present
        if not symbol.endswith(".NS") and not symbol.endswith(".BO"):
            return f"{symbol}.NS"
        return symbol

    def fetch_equity_history(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime
    ) -> Optional[pl.DataFrame]:
        """
        Fetch historical OHLCV data for an equity symbol using curl_cffi.

        Args:
            symbol: Stock symbol (e.g., "RELIANCE" or "RELIANCE.NS")
            start_date: Start date for historical data
            end_date: End date for historical data

        Returns:
            Polars DataFrame with OHLCV data, or None if failed
        """
        yahoo_symbol = self._to_yahoo_symbol(symbol)
        nse_symbol = symbol.replace(".NS", "").replace(".BO", "")

        logger.info(f"Fetching {nse_symbol} data from {start_date.date()} to {end_date.date()}")

        # Apply rate limiting
        self._rate_limit()

        try:
            # Convert dates to Unix timestamps
            start_ts = int(start_date.timestamp())
            end_ts = int(end_date.timestamp())

            # Yahoo Finance API endpoint
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_symbol}"
            params = {
                'period1': start_ts,
                'period2': end_ts,
                'interval': '1d',
                'events': 'history'
            }

            # Use curl_cffi with Chrome impersonation to bypass TLS fingerprinting
            response = curl_requests.get(
                url,
                params=params,
                impersonate='chrome',  # Mimic Chrome browser TLS fingerprint
                timeout=10
            )

            if response.status_code != 200:
                logger.warning(f"HTTP {response.status_code} for {yahoo_symbol}")
                return None

            data = response.json()

            # Parse Yahoo Finance API response
            chart = data.get('chart', {})
            result = chart.get('result', [])

            if not result:
                logger.warning(f"No data in response for {yahoo_symbol}")
                return None

            quote = result[0]
            timestamps = quote.get('timestamp', [])
            indicators = quote.get('indicators', {})
            quote_data = indicators.get('quote', [{}])[0]

            # Extract OHLCV data
            opens = quote_data.get('open', [])
            highs = quote_data.get('high', [])
            lows = quote_data.get('low', [])
            closes = quote_data.get('close', [])
            volumes = quote_data.get('volume', [])

            if not timestamps or not closes:
                logger.warning(f"Empty data arrays for {yahoo_symbol}")
                return None

            # Build DataFrame
            rows = []
            for i in range(len(timestamps)):
                # Skip rows with None values
                if closes[i] is None:
                    continue

                row = {
                    'time': datetime.fromtimestamp(timestamps[i]),
                    'symbol': nse_symbol,
                    'open': opens[i] if opens[i] is not None else closes[i],
                    'high': highs[i] if highs[i] is not None else closes[i],
                    'low': lows[i] if lows[i] is not None else closes[i],
                    'close': closes[i],
                    'volume': int(volumes[i]) if volumes[i] is not None else 0,
                    'delivery_volume': int(volumes[i]) // 2 if volumes[i] is not None else 0
                }
                rows.append(row)

            if not rows:
                logger.warning(f"No valid data rows for {yahoo_symbol}")
                return None

            # Convert to Polars DataFrame
            df = pl.DataFrame(rows)

            # Ensure time is datetime
            df = df.with_columns([
                pl.col("time").cast(pl.Datetime("us"))
            ])

            logger.info(f"✅ Fetched {len(df)} rows for {nse_symbol}")

            return df

        except Exception as e:
            logger.error(f"Error fetching {yahoo_symbol}: {e}")
            return None

    def fetch_multiple_symbols(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, pl.DataFrame]:
        """
        Fetch historical data for multiple symbols.

        Args:
            symbols: List of stock symbols
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary mapping symbol -> DataFrame
        """
        logger.info(f"Fetching data for {len(symbols)} symbols")

        results = {}

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Progress: {i}/{len(symbols)} - {symbol}")

            df = self.fetch_equity_history(symbol, start_date, end_date)

            if df is not None:
                results[symbol] = df
            else:
                logger.warning(f"Failed to fetch data for {symbol}")

        logger.info(f"✅ Successfully fetched {len(results)}/{len(symbols)} symbols")

        return results

    def fetch_index_history(
        self,
        index_name: str,
        start_date: datetime,
        end_date: datetime
    ) -> Optional[pl.DataFrame]:
        """
        Fetch historical data for an index using curl_cffi.

        Args:
            index_name: Index symbol (e.g., "^NSEI" for Nifty 50)
            start_date: Start date
            end_date: End date

        Returns:
            Polars DataFrame with index data
        """
        logger.info(f"Fetching index {index_name} from {start_date.date()} to {end_date.date()}")

        self._rate_limit()

        try:
            # Convert dates to Unix timestamps
            start_ts = int(start_date.timestamp())
            end_ts = int(end_date.timestamp())

            # Yahoo Finance API endpoint
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{index_name}"
            params = {
                'period1': start_ts,
                'period2': end_ts,
                'interval': '1d',
                'events': 'history'
            }

            # Use curl_cffi with Chrome impersonation
            response = curl_requests.get(
                url,
                params=params,
                impersonate='chrome',
                timeout=10
            )

            if response.status_code != 200:
                logger.warning(f"HTTP {response.status_code} for {index_name}")
                return None

            data = response.json()

            # Parse Yahoo Finance API response
            chart = data.get('chart', {})
            result = chart.get('result', [])

            if not result:
                logger.warning(f"No data in response for {index_name}")
                return None

            quote = result[0]
            timestamps = quote.get('timestamp', [])
            indicators = quote.get('indicators', {})
            quote_data = indicators.get('quote', [{}])[0]

            # Extract OHLCV data
            opens = quote_data.get('open', [])
            highs = quote_data.get('high', [])
            lows = quote_data.get('low', [])
            closes = quote_data.get('close', [])
            volumes = quote_data.get('volume', [])

            if not timestamps or not closes:
                logger.warning(f"Empty data arrays for {index_name}")
                return None

            # Build DataFrame
            rows = []
            for i in range(len(timestamps)):
                # Skip rows with None values
                if closes[i] is None:
                    continue

                row = {
                    'time': datetime.fromtimestamp(timestamps[i]),
                    'symbol': index_name,
                    'open': opens[i] if opens[i] is not None else closes[i],
                    'high': highs[i] if highs[i] is not None else closes[i],
                    'low': lows[i] if lows[i] is not None else closes[i],
                    'close': closes[i],
                    'volume': int(volumes[i]) if volumes[i] is not None else 0
                }
                rows.append(row)

            if not rows:
                logger.warning(f"No valid data rows for {index_name}")
                return None

            # Convert to Polars DataFrame
            df = pl.DataFrame(rows)

            # Ensure time is datetime
            df = df.with_columns([
                pl.col("time").cast(pl.Datetime("us"))
            ])

            logger.info(f"✅ Fetched {len(df)} rows for {index_name}")

            return df

        except Exception as e:
            logger.error(f"Error fetching index {index_name}: {e}")
            return None
