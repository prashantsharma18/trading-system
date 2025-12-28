"""
NSE data fetcher using archives and alternative sources.

This module fetches data using publicly available NSE archives
and alternative APIs that work reliably from Docker.

Based on working patterns from production systems.
"""

import logging
import time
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

    def __init__(self, rate_limit_delay: float = 1.0):
        """
        Initialize fetcher.

        Args:
            rate_limit_delay: Seconds between requests
        """
        self.rate_limit_delay = rate_limit_delay
        self.last_request_time = 0.0
        self.session = requests.Session()

        logger.info("NSE Data Fetcher initialized")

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

        Args:
            date: Date to fetch

        Returns:
            DataFrame with all stocks for that day
        """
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
                    symbol_data = bhav_df[bhav_df['SYMBOL'] == symbol]

                    if not symbol_data.empty:
                        # Extract OHLCV data using correct column names
                        # Columns: ' OPEN_PRICE', ' HIGH_PRICE', ' LOW_PRICE', ' CLOSE_PRICE', ' TTL_TRD_QNTY', ' DELIV_QTY'
                        for _, row in symbol_data.iterrows():
                            try:
                                # Strip whitespace from column names
                                open_price = float(row.get(' OPEN_PRICE', 0))
                                high_price = float(row.get(' HIGH_PRICE', 0))
                                low_price = float(row.get(' LOW_PRICE', 0))
                                close_price = float(row.get(' CLOSE_PRICE', 0))
                                volume = int(row.get(' TTL_TRD_QNTY', 0))
                                deliv_qty = row.get(' DELIV_QTY', '-')

                                # Handle delivery quantity (might be '-' for some series)
                                try:
                                    delivery_volume = int(deliv_qty) if deliv_qty != '-' else volume // 2
                                except:
                                    delivery_volume = volume // 2

                                data_row = {
                                    'time': current_date,
                                    'symbol': symbol,
                                    'open': open_price,
                                    'high': high_price,
                                    'low': low_price,
                                    'close': close_price,
                                    'volume': volume,
                                    'delivery_volume': delivery_volume
                                }
                                all_data.append(data_row)
                            except Exception as e:
                                logger.warning(f"Error parsing row for {symbol} on {current_date.date()}: {e}")

            current_date += timedelta(days=1)

        if not all_data:
            logger.warning(f"No data found for {symbol}")
            return None

        # Convert to Polars DataFrame
        df = pl.DataFrame(all_data)

        logger.info(f"✅ Fetched {len(df)} rows for {symbol}")

        return df

    def fetch_multiple_symbols(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, pl.DataFrame]:
        """
        Fetch data for multiple symbols.

        Args:
            symbols: List of symbols
            start_date: Start date
            end_date: End date

        Returns:
            Dict mapping symbol to DataFrame
        """
        logger.info(f"Fetching {len(symbols)} symbols...")

        results = {}

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Progress: {i}/{len(symbols)} - {symbol}")

            df = self.fetch_historical_data(symbol, start_date, end_date)

            if df is not None:
                results[symbol] = df

        logger.info(f"✅ Successfully fetched {len(results)}/{len(symbols)} symbols")

        return results
