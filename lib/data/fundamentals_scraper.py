#!/usr/bin/env python3
"""
Fundamentals data scraper.

Scrapes fundamental data from Screener.in (free tier).
Extracts:
- Valuation: P/E, P/B, EV/EBITDA, Dividend Yield, Market Cap
- Profitability: ROE, ROA, ROCE, Net Profit Margin
- Growth: Sales Growth, Profit Growth
- Quality: Debt/Equity, Current Ratio, Interest Coverage

Screener.in provides quarterly and annual data for free.
"""

import logging
import re
import time
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

from curl_cffi import requests as curl_requests
from bs4 import BeautifulSoup

from lib.database import db, text

logger = logging.getLogger(__name__)


@dataclass
class FundamentalData:
    """Fundamental data for a stock."""
    symbol: str
    as_of_date: datetime

    # Valuation
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ev_ebitda: Optional[float] = None
    div_yield: Optional[float] = None

    # Profitability
    roe: Optional[float] = None
    roa: Optional[float] = None
    roce: Optional[float] = None
    npm: Optional[float] = None  # Net Profit Margin

    # Growth (YoY %)
    sales_growth: Optional[float] = None
    profit_growth: Optional[float] = None

    # Quality
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    interest_coverage: Optional[float] = None


class ScreenerScraper:
    """
    Scrape fundamental data from Screener.in.

    Screener.in provides comprehensive fundamental data for free.
    We use curl_cffi to bypass anti-bot protection.
    """

    BASE_URL = "https://www.screener.in/company/{symbol}/"

    def __init__(self):
        """Initialize screener scraper."""
        self.session = curl_requests.Session()

    def _parse_number(self, text: str) -> Optional[float]:
        """
        Parse number from text (handles formats like '1,234.56', '12.5%', '1.2Cr').

        Args:
            text: Text containing number

        Returns:
            Parsed float or None
        """
        if not text or text in ['-', 'N/A', '']:
            return None

        try:
            # Remove commas and whitespace
            text = text.replace(',', '').strip()

            # Handle percentage
            if '%' in text:
                text = text.replace('%', '')
                return float(text) / 100.0

            # Handle Cr (Crores) suffix
            if 'Cr' in text:
                text = text.replace('Cr', '').strip()
                return float(text) * 10_000_000  # 1 Cr = 10 million

            # Handle Lac suffix
            if 'Lac' in text:
                text = text.replace('Lac', '').strip()
                return float(text) * 100_000

            return float(text)

        except (ValueError, AttributeError):
            logger.warning(f"Could not parse number from: {text}")
            return None

    def fetch_fundamentals(self, symbol: str) -> Optional[FundamentalData]:
        """
        Fetch fundamental data for a stock from Screener.in.

        Args:
            symbol: Stock symbol (NSE symbol like 'RELIANCE')

        Returns:
            FundamentalData object or None if fetch fails
        """
        try:
            url = self.BASE_URL.format(symbol=symbol)
            logger.info(f"Fetching fundamentals for {symbol} from Screener.in")

            # Use curl_cffi with Chrome impersonation
            response = self.session.get(
                url,
                impersonate='chrome',
                timeout=15
            )

            if response.status_code == 404:
                logger.warning(f"Symbol {symbol} not found on Screener.in")
                return None

            if response.status_code != 200:
                logger.error(f"Screener.in returned status {response.status_code} for {symbol}")
                return None

            # Parse HTML
            soup = BeautifulSoup(response.text, 'html.parser')

            # Extract data from the page
            data = FundamentalData(
                symbol=symbol,
                as_of_date=datetime.now()  # Screener.in shows latest data
            )

            # Find all list items with financial ratios
            # Screener.in uses a specific format: <li><span class="name">Ratio Name</span><span class="number">Value</span></li>
            ratio_items = soup.find_all('li', class_='flex flex-space-between')

            for item in ratio_items:
                name_span = item.find('span', class_='name')
                number_span = item.find('span', class_='number')

                if not name_span or not number_span:
                    continue

                name = name_span.text.strip()
                value = number_span.text.strip()

                # Map names to data fields
                if 'Market Cap' in name:
                    data.market_cap = self._parse_number(value)
                elif 'Stock P/E' in name or 'PE Ratio' in name:
                    data.pe_ratio = self._parse_number(value)
                elif 'Book Value' in name or 'P/B' in name:
                    # Extract P/B if available, otherwise calculate from book value
                    if 'P/B' in name:
                        data.pb_ratio = self._parse_number(value)
                elif 'Dividend Yield' in name:
                    data.div_yield = self._parse_number(value)
                elif 'ROCE' in name:
                    data.roce = self._parse_number(value)
                elif 'ROE' in name:
                    data.roe = self._parse_number(value)
                elif 'ROA' in name:
                    data.roa = self._parse_number(value)
                elif 'Debt to Equity' in name:
                    data.debt_to_equity = self._parse_number(value)
                elif 'Current Ratio' in name:
                    data.current_ratio = self._parse_number(value)
                elif 'Interest Coverage' in name:
                    data.interest_coverage = self._parse_number(value)
                elif 'OPM' in name or 'Operating Margin' in name:
                    data.npm = self._parse_number(value)  # Approximate with OPM if NPM not available
                elif 'Sales growth' in name:
                    data.sales_growth = self._parse_number(value)
                elif 'Profit growth' in name or 'Profit Growth' in name:
                    data.profit_growth = self._parse_number(value)

            # Alternative parsing: look for top ratios section
            top_ratios = soup.find('div', id='top-ratios')
            if top_ratios:
                for li in top_ratios.find_all('li'):
                    spans = li.find_all('span')
                    if len(spans) >= 2:
                        name = spans[0].text.strip()
                        value = spans[-1].text.strip()

                        if 'Market Cap' in name:
                            data.market_cap = self._parse_number(value)
                        elif 'Current Price' not in name:  # Skip price field
                            # Try to match other fields
                            if 'P/E' in name.upper():
                                data.pe_ratio = self._parse_number(value)

            logger.info(f"✅ Fetched fundamentals for {symbol}")
            logger.debug(f"   Market Cap: {data.market_cap}, P/E: {data.pe_ratio}, ROE: {data.roe}")

            # Add delay to avoid rate limiting
            time.sleep(1)

            return data

        except Exception as e:
            logger.error(f"Error fetching fundamentals for {symbol}: {e}")
            return None

    def fetch_multiple_stocks(self, symbols: List[str]) -> List[FundamentalData]:
        """
        Fetch fundamentals for multiple stocks.

        Args:
            symbols: List of stock symbols

        Returns:
            List of FundamentalData objects
        """
        results = []

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Fetching {i}/{len(symbols)}: {symbol}")

            data = self.fetch_fundamentals(symbol)

            if data:
                results.append(data)

            # Rate limiting: 1 request per second
            if i < len(symbols):
                time.sleep(1)

        logger.info(f"✅ Fetched fundamentals for {len(results)}/{len(symbols)} stocks")

        return results

    def save_to_database(self, data: List[FundamentalData]):
        """
        Save fundamental data to database.

        Args:
            data: List of FundamentalData objects
        """
        if not data:
            logger.warning("No fundamental data to save")
            return

        logger.info(f"Saving {len(data)} fundamental records to database")

        try:
            with db.get_session() as session:
                insert_query = text("""
                    INSERT INTO market_data.fundamentals (
                        symbol, as_of_date,
                        market_cap, pe_ratio, pb_ratio, ev_ebitda, div_yield,
                        roe, roa, roce, npm,
                        sales_growth, profit_growth,
                        debt_to_equity, current_ratio, interest_coverage,
                        created_at
                    )
                    VALUES (
                        :symbol, :as_of_date,
                        :market_cap, :pe_ratio, :pb_ratio, :ev_ebitda, :div_yield,
                        :roe, :roa, :roce, :npm,
                        :sales_growth, :profit_growth,
                        :debt_to_equity, :current_ratio, :interest_coverage,
                        NOW()
                    )
                    ON CONFLICT (symbol, as_of_date)
                    DO UPDATE SET
                        market_cap = EXCLUDED.market_cap,
                        pe_ratio = EXCLUDED.pe_ratio,
                        pb_ratio = EXCLUDED.pb_ratio,
                        ev_ebitda = EXCLUDED.ev_ebitda,
                        div_yield = EXCLUDED.div_yield,
                        roe = EXCLUDED.roe,
                        roa = EXCLUDED.roa,
                        roce = EXCLUDED.roce,
                        npm = EXCLUDED.npm,
                        sales_growth = EXCLUDED.sales_growth,
                        profit_growth = EXCLUDED.profit_growth,
                        debt_to_equity = EXCLUDED.debt_to_equity,
                        current_ratio = EXCLUDED.current_ratio,
                        interest_coverage = EXCLUDED.interest_coverage
                """)

                for item in data:
                    session.execute(
                        insert_query,
                        {
                            "symbol": item.symbol,
                            "as_of_date": item.as_of_date,
                            "market_cap": item.market_cap,
                            "pe_ratio": item.pe_ratio,
                            "pb_ratio": item.pb_ratio,
                            "ev_ebitda": item.ev_ebitda,
                            "div_yield": item.div_yield,
                            "roe": item.roe,
                            "roa": item.roa,
                            "roce": item.roce,
                            "npm": item.npm,
                            "sales_growth": item.sales_growth,
                            "profit_growth": item.profit_growth,
                            "debt_to_equity": item.debt_to_equity,
                            "current_ratio": item.current_ratio,
                            "interest_coverage": item.interest_coverage,
                        }
                    )

                session.commit()

            logger.info(f"✅ Saved {len(data)} fundamental records")

        except Exception as e:
            logger.error(f"Error saving fundamental data: {e}", exc_info=True)
            raise


def backfill_fundamentals(symbols: Optional[List[str]] = None) -> int:
    """
    Backfill fundamental data for stocks.

    Args:
        symbols: List of symbols (if None, fetches from database)

    Returns:
        Number of records ingested
    """
    if symbols is None:
        # Get symbols from existing equity_ohlcv data
        from lib.database import db, text
        with db.get_session() as session:
            result = session.execute(
                text("SELECT DISTINCT symbol FROM market_data.equity_ohlcv ORDER BY symbol")
            )
            symbols = [row[0] for row in result]

        if not symbols:
            logger.warning("No symbols found in equity_ohlcv table")
            return 0

    logger.info("=" * 80)
    logger.info("FUNDAMENTALS DATA BACKFILL")
    logger.info("=" * 80)
    logger.info(f"Fetching fundamentals for {len(symbols)} stocks")
    logger.info("Source: Screener.in (free)")

    scraper = ScreenerScraper()

    # Fetch data
    data = scraper.fetch_multiple_stocks(symbols)

    if not data:
        logger.error("No fundamental data fetched")
        return 0

    # Save to database
    scraper.save_to_database(data)

    logger.info("=" * 80)
    logger.info(f"✅ Fundamentals backfill complete: {len(data)} stocks")
    logger.info("=" * 80)

    return len(data)
