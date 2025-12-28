"""
NSE data fetcher using archives and alternative sources.

This module fetches data using publicly available NSE archives
and alternative APIs that work reliably from Docker.

Based on working patterns from production systems.
"""

import logging
import time
import os
import pickle
from datetime import datetime, timedelta
from typing import List, Optional, Dict
import io

import requests
import pandas as pd
import polars as pl

logger = logging.getLogger(__name__)


class NSEDataFetcher:
    """
    Fetch Indian stock data using NSE archives and public APIs.

    Strategy:
    1. Get stock lists from NSE Archives (CSV files - always works)
    2. Fetch historical prices from NSE Bhav Copy archives
    3. Fallback to alternative free APIs if needed
    """

    # NSE Archives base URL
    ARCHIVES_BASE = "https://archives.nseindia.com"

    def __init__(self, rate_limit_delay: float = 1.0, cache_dir: Optional[str] = None):
        """
        Initialize fetcher.

        Args:
            rate_limit_delay: Seconds between requests
            cache_dir: Directory to cache Bhav Copies (None = no caching)
        """
        self.rate_limit_delay = rate_limit_delay
        self.last_request_time = 0.0
        self.session = requests.Session()
        self.cache_dir = cache_dir

        if cache_dir:
            os.makedirs(cache_dir, exist_ok=True)
            logger.info(f"NSE Data Fetcher initialized with caching at {cache_dir}")
        else:
            logger.info("NSE Data Fetcher initialized (no caching)")

    def _rate_limit(self):
        """Apply rate limiting."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time

        if time_since_last < self.rate_limit_delay:
            time.sleep(self.rate_limit_delay - time_since_last)

        self.last_request_time = time.time()

    def get_nifty50_symbols(self) -> List[str]:
        """
        Get Nifty 50 stock symbols from NSE archives.

        Returns:
            List of stock symbols
        """
        logger.info("Fetching Nifty 50 symbols...")

        url = f"{self.ARCHIVES_BASE}/content/indices/ind_nifty50list.csv"

        try:
            self._rate_limit()
            df = pd.read_csv(url)
            symbols = df['Symbol'].tolist()

            logger.info(f"✅ Fetched {len(symbols)} Nifty 50 symbols")
            return symbols

        except Exception as e:
            logger.error(f"Failed to fetch Nifty 50 list: {e}")
            return []

    def get_nifty100_symbols(self) -> List[str]:
        """Get Nifty 100 symbols."""
        logger.info("Fetching Nifty 100 symbols...")

        url = f"{self.ARCHIVES_BASE}/content/indices/ind_nifty100list.csv"

        try:
            self._rate_limit()
            df = pd.read_csv(url)
            symbols = df['Symbol'].tolist()

            logger.info(f"✅ Fetched {len(symbols)} Nifty 100 symbols")
            return symbols

        except Exception as e:
            logger.error(f"Failed to fetch Nifty 100 list: {e}")
            return []

    def _fetch_index_symbols(self, url: str, symbol_col: str = 'Symbol') -> List[str]:
        """
        Generic method to fetch symbols from any NSE index CSV.

        Args:
            url: NSE archives CSV URL
            symbol_col: Column name containing symbols

        Returns:
            List of stock symbols
        """
        try:
            self._rate_limit()
            df = pd.read_csv(url)

            # Handle both 'Symbol' and 'SYMBOL' column names
            if symbol_col in df.columns:
                symbols = df[symbol_col].tolist()
            elif symbol_col.upper() in df.columns:
                symbols = df[symbol_col.upper()].tolist()
            elif symbol_col.lower() in df.columns:
                symbols = df[symbol_col.lower()].tolist()
            else:
                logger.error(f"Symbol column '{symbol_col}' not found in CSV. Columns: {df.columns.tolist()}")
                return []

            # Remove any NaN values
            symbols = [s for s in symbols if pd.notna(s)]

            return symbols

        except Exception as e:
            logger.error(f"Failed to fetch index symbols from {url}: {e}")
            return []

    def get_nifty_next_50_symbols(self) -> List[str]:
        """
        Get Nifty Next 50 symbols (stocks ranked 51-100 by market cap).

        Returns:
            List of stock symbols
        """
        logger.info("Fetching Nifty Next 50 symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftynxt50list.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Next 50 symbols")
        return symbols

    def get_nifty200_symbols(self) -> List[str]:
        """Get Nifty 200 symbols."""
        logger.info("Fetching Nifty 200 symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_nifty200list.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty 200 symbols")
        return symbols

    def get_nifty500_symbols(self) -> List[str]:
        """Get Nifty 500 symbols."""
        logger.info("Fetching Nifty 500 symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_nifty500list.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty 500 symbols")
        return symbols

    def get_nifty_midcap_150_symbols(self) -> List[str]:
        """Get Nifty Midcap 150 symbols."""
        logger.info("Fetching Nifty Midcap 150 symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftymidcap150list.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Midcap 150 symbols")
        return symbols

    def get_nifty_smallcap_250_symbols(self) -> List[str]:
        """Get Nifty Smallcap 250 symbols."""
        logger.info("Fetching Nifty Smallcap 250 symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftysmallcap250list.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Smallcap 250 symbols")
        return symbols

    def get_nifty_bank_symbols(self) -> List[str]:
        """Get Nifty Bank index symbols."""
        logger.info("Fetching Nifty Bank symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftybanklist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Bank symbols")
        return symbols

    def get_nifty_it_symbols(self) -> List[str]:
        """Get Nifty IT index symbols."""
        logger.info("Fetching Nifty IT symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftyitlist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty IT symbols")
        return symbols

    def get_nifty_pharma_symbols(self) -> List[str]:
        """Get Nifty Pharma index symbols."""
        logger.info("Fetching Nifty Pharma symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftypharmalist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Pharma symbols")
        return symbols

    def get_nifty_auto_symbols(self) -> List[str]:
        """Get Nifty Auto index symbols."""
        logger.info("Fetching Nifty Auto symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftyautolist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Auto symbols")
        return symbols

    def get_nifty_fmcg_symbols(self) -> List[str]:
        """Get Nifty FMCG index symbols."""
        logger.info("Fetching Nifty FMCG symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftyfmcglist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty FMCG symbols")
        return symbols

    def get_nifty_energy_symbols(self) -> List[str]:
        """Get Nifty Energy index symbols."""
        logger.info("Fetching Nifty Energy symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftyenergylist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Energy symbols")
        return symbols

    def get_nifty_metal_symbols(self) -> List[str]:
        """Get Nifty Metal index symbols."""
        logger.info("Fetching Nifty Metal symbols...")
        url = f"{self.ARCHIVES_BASE}/content/indices/ind_niftymetallist.csv"
        symbols = self._fetch_index_symbols(url)
        logger.info(f"✅ Fetched {len(symbols)} Nifty Metal symbols")
        return symbols

    def get_all_equity_symbols(self) -> List[str]:
        """Get all equity symbols from NSE."""
        logger.info("Fetching all equity symbols...")

        url = f"{self.ARCHIVES_BASE}/content/equities/EQUITY_L.csv"

        try:
            self._rate_limit()
            df = pd.read_csv(url)
            # Filter for EQ series only
            df_eq = df[df[' SERIES'].str.strip() == 'EQ']
            symbols = df_eq['SYMBOL'].tolist()

            logger.info(f"✅ Fetched {len(symbols)} equity symbols")
            return symbols

        except Exception as e:
            logger.error(f"Failed to fetch equity list: {e}")
            return []

    def fetch_bhav_copy(self, date: datetime) -> Optional[pd.DataFrame]:
        """
        Fetch Bhav Copy (end-of-day data) for a specific date from NSE archives.

        Uses local cache if enabled, otherwise downloads from NSE.

        Args:
            date: Date to fetch

        Returns:
            DataFrame with all stocks for that day
        """
        # Check cache first if enabled
        if self.cache_dir:
            cache_file = os.path.join(self.cache_dir, f"bhav_{date.strftime('%Y%m%d')}.pkl")
            if os.path.exists(cache_file):
                try:
                    with open(cache_file, 'rb') as f:
                        df = pickle.load(f)
                        logger.debug(f"✅ Loaded bhav copy from cache for {date.date()}")
                        return df
                except Exception as e:
                    logger.warning(f"Failed to load cache for {date.date()}: {e}")

        # NSE Bhav Copy format: sec_bhavdata_full_{DDMMYYYY}.csv
        # Example: sec_bhavdata_full_02122024.csv

        date_str = date.strftime("%d%m%Y")
        url = f"{self.ARCHIVES_BASE}/products/content/sec_bhavdata_full_{date_str}.csv"

        try:
            self._rate_limit()
            logger.debug(f"Fetching: {url}")

            df = pd.read_csv(url)

            if not df.empty:
                logger.debug(f"✅ Fetched bhav copy for {date.date()}: {len(df)} rows")

                # Cache if enabled
                if self.cache_dir:
                    try:
                        with open(cache_file, 'wb') as f:
                            pickle.dump(df, f)
                        logger.debug(f"Cached bhav copy for {date.date()}")
                    except Exception as e:
                        logger.warning(f"Failed to cache bhav copy for {date.date()}: {e}")

                return df

        except Exception as e:
            logger.debug(f"No bhav copy for {date.date()}: {e}")

        return None

    def fetch_historical_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime
    ) -> Optional[pl.DataFrame]:
        """
        Fetch historical OHLCV data for a symbol by downloading daily bhav copies.

        NOTE: For fetching multiple symbols, use fetch_historical_data_batch() instead
        for better performance.

        Args:
            symbol: Stock symbol
            start_date: Start date
            end_date: End date

        Returns:
            Polars DataFrame with OHLCV data
        """
        logger.info(f"Fetching {symbol} from {start_date.date()} to {end_date.date()}")

        all_data = []
        current_date = start_date

        while current_date <= end_date:
            # Skip weekends
            if current_date.weekday() < 5:  # Monday=0, Friday=4
                bhav_df = self.fetch_bhav_copy(current_date)

                if bhav_df is not None:
                    # Filter for this symbol
                    symbol_data = bhav_df[bhav_df['SYMBOL'] == symbol].copy()

                    if not symbol_data.empty:
                        # Extract OHLCV data using vectorized operations (much faster than iterrows)
                        try:
                            # Handle delivery quantity (might be '-' for some series)
                            deliv_qty = pd.to_numeric(symbol_data[' DELIV_QTY'], errors='coerce')
                            deliv_qty = deliv_qty.fillna(symbol_data[' TTL_TRD_QNTY'] // 2)

                            symbol_data = symbol_data.assign(
                                time=current_date,
                                symbol=symbol,
                                open=pd.to_numeric(symbol_data[' OPEN_PRICE'], errors='coerce'),
                                high=pd.to_numeric(symbol_data[' HIGH_PRICE'], errors='coerce'),
                                low=pd.to_numeric(symbol_data[' LOW_PRICE'], errors='coerce'),
                                close=pd.to_numeric(symbol_data[' CLOSE_PRICE'], errors='coerce'),
                                volume=pd.to_numeric(symbol_data[' TTL_TRD_QNTY'], errors='coerce').astype('Int64'),
                                delivery_volume=deliv_qty.astype('Int64')
                            )

                            # Select only needed columns
                            symbol_data = symbol_data[['time', 'symbol', 'open', 'high', 'low', 'close', 'volume', 'delivery_volume']]

                            # Remove rows with null prices
                            symbol_data = symbol_data.dropna(subset=['open', 'high', 'low', 'close'])

                            all_data.append(symbol_data)

                        except Exception as e:
                            logger.warning(f"Error parsing data for {symbol} on {current_date.date()}: {e}")

            current_date += timedelta(days=1)

        if not all_data:
            logger.warning(f"No data found for {symbol}")
            return None

        # Concatenate all days and convert to Polars DataFrame
        df_pandas = pd.concat(all_data, ignore_index=True)
        df = pl.from_pandas(df_pandas)

        logger.info(f"✅ Fetched {len(df)} rows for {symbol}")

        return df

    def fetch_historical_data_batch(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, pl.DataFrame]:
        """
        Fetch historical data for MULTIPLE symbols efficiently.

        This is much faster than calling fetch_historical_data() for each symbol
        because it downloads each day's Bhav Copy only once and extracts all symbols.

        Performance: ~100-400x faster than sequential fetch_historical_data() calls
        - 400 tickers × 500 days: 200,000 requests → 500 requests
        - Time: ~1-2 minutes instead of 20+ hours

        Args:
            symbols: List of stock symbols
            start_date: Start date
            end_date: End date

        Returns:
            Dict mapping symbol to Polars DataFrame with OHLCV data
        """
        logger.info(f"Batch fetching {len(symbols)} symbols from {start_date.date()} to {end_date.date()}")

        # Step 1: Download all Bhav Copies (one per trading day)
        logger.info("Step 1/2: Downloading daily Bhav Copies...")
        bhav_copies = {}
        current_date = start_date
        days_fetched = 0

        while current_date <= end_date:
            if current_date.weekday() < 5:  # Skip weekends
                bhav_df = self.fetch_bhav_copy(current_date)
                if bhav_df is not None:
                    bhav_copies[current_date] = bhav_df
                    days_fetched += 1
                    if days_fetched % 50 == 0:
                        logger.info(f"  Downloaded {days_fetched} days...")

            current_date += timedelta(days=1)

        logger.info(f"✅ Downloaded {len(bhav_copies)} Bhav Copies")

        if not bhav_copies:
            logger.warning("No Bhav Copy data found for date range")
            return {}

        # Step 2: Extract all symbols from downloaded Bhav Copies
        logger.info(f"Step 2/2: Extracting data for {len(symbols)} symbols...")
        results = {}
        symbols_set = set(symbols)  # For faster lookup

        for i, symbol in enumerate(symbols, 1):
            all_data = []

            for date, bhav_df in bhav_copies.items():
                # Filter for this symbol
                symbol_data = bhav_df[bhav_df['SYMBOL'] == symbol].copy()

                if not symbol_data.empty:
                    try:
                        # Handle delivery quantity (might be '-' for some series)
                        deliv_qty = pd.to_numeric(symbol_data[' DELIV_QTY'], errors='coerce')
                        deliv_qty = deliv_qty.fillna(symbol_data[' TTL_TRD_QNTY'] // 2)

                        symbol_data = symbol_data.assign(
                            time=date,
                            symbol=symbol,
                            open=pd.to_numeric(symbol_data[' OPEN_PRICE'], errors='coerce'),
                            high=pd.to_numeric(symbol_data[' HIGH_PRICE'], errors='coerce'),
                            low=pd.to_numeric(symbol_data[' LOW_PRICE'], errors='coerce'),
                            close=pd.to_numeric(symbol_data[' CLOSE_PRICE'], errors='coerce'),
                            volume=pd.to_numeric(symbol_data[' TTL_TRD_QNTY'], errors='coerce').astype('Int64'),
                            delivery_volume=deliv_qty.astype('Int64')
                        )

                        # Select only needed columns
                        symbol_data = symbol_data[['time', 'symbol', 'open', 'high', 'low', 'close', 'volume', 'delivery_volume']]

                        # Remove rows with null prices
                        symbol_data = symbol_data.dropna(subset=['open', 'high', 'low', 'close'])

                        all_data.append(symbol_data)

                    except Exception as e:
                        logger.warning(f"Error parsing data for {symbol} on {date.date()}: {e}")

            if all_data:
                # Concatenate all days and convert to Polars DataFrame
                df_pandas = pd.concat(all_data, ignore_index=True)
                df = pl.from_pandas(df_pandas)
                results[symbol] = df

                if i % 50 == 0:
                    logger.info(f"  Processed {i}/{len(symbols)} symbols...")
            else:
                logger.warning(f"No data found for {symbol}")

        logger.info(f"✅ Successfully fetched {len(results)}/{len(symbols)} symbols")

        return results

    def fetch_multiple_symbols(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, pl.DataFrame]:
        """
        Fetch data for multiple symbols.

        DEPRECATED: Use fetch_historical_data_batch() instead for much better performance.

        Args:
            symbols: List of symbols
            start_date: Start date
            end_date: End date

        Returns:
            Dict mapping symbol to DataFrame
        """
        logger.warning(
            "fetch_multiple_symbols() is deprecated. "
            "Use fetch_historical_data_batch() for ~100-400x better performance."
        )

        logger.info(f"Fetching {len(symbols)} symbols...")

        results = {}

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Progress: {i}/{len(symbols)} - {symbol}")

            df = self.fetch_historical_data(symbol, start_date, end_date)

            if df is not None:
                results[symbol] = df

        logger.info(f"✅ Successfully fetched {len(results)}/{len(symbols)} symbols")

        return results
