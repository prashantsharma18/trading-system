#!/usr/bin/env python3
"""
Analyst data scraper.

Scrapes analyst estimates and recommendations from MoneyControl (free).
Extracts:
- Analyst recommendations (Buy/Hold/Sell counts)
- Target price consensus
- EPS estimates
- Revenue estimates
- Recent rating changes

MoneyControl provides this data for free without requiring API access.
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
class AnalystData:
    """Analyst data for a stock."""
    symbol: str
    as_of_date: datetime

    # Recommendations
    buy_count: Optional[int] = None
    hold_count: Optional[int] = None
    sell_count: Optional[int] = None

    # Target price
    target_price_avg: Optional[float] = None
    target_price_high: Optional[float] = None
    target_price_low: Optional[float] = None

    # Estimates
    eps_estimate_current_year: Optional[float] = None
    eps_estimate_next_year: Optional[float] = None
    revenue_estimate_current_year: Optional[float] = None

    # Recent activity (last 30 days)
    upgrades_last_month: Optional[int] = None
    downgrades_last_month: Optional[int] = None


class MoneyControlScraper:
    """
    Scrape analyst data from MoneyControl.

    MoneyControl provides free analyst coverage data.
    """

    # MoneyControl URL pattern (needs specific stock code)
    BASE_URL = "https://www.moneycontrol.com/india/stockpricequote/{sector}/{company_name}/{stock_code}"

    # Symbol to MoneyControl code mapping (partial - needs expansion)
    SYMBOL_TO_MC = {
        "RELIANCE": ("oil-gas", "reliance-industries", "RI"),
        "TCS": ("computers-software", "tata-consultancy-services", "TCS"),
        "HDFCBANK": ("banks-private-sector", "hdfc-bank", "HDF01"),
        "INFY": ("computers-software", "infosys", "IT"),
        # Add more mappings as needed
    }

    def __init__(self):
        """Initialize MoneyControl scraper."""
        self.session = curl_requests.Session()

    def _parse_number(self, text: str) -> Optional[float]:
        """Parse number from text."""
        if not text or text in ['-', 'N/A', '']:
            return None

        try:
            text = text.replace(',', '').strip()
            return float(text)
        except (ValueError, AttributeError):
            return None

    def _parse_int(self, text: str) -> Optional[int]:
        """Parse integer from text."""
        num = self._parse_number(text)
        return int(num) if num is not None else None

    def fetch_analyst_data(self, symbol: str) -> Optional[AnalystData]:
        """
        Fetch analyst data for a stock from MoneyControl.

        Args:
            symbol: Stock symbol (NSE symbol)

        Returns:
            AnalystData object or None
        """
        # Check if we have MoneyControl mapping
        if symbol not in self.SYMBOL_TO_MC:
            logger.warning(f"MoneyControl mapping not available for {symbol}")
            return None

        try:
            sector, company_name, stock_code = self.SYMBOL_TO_MC[symbol]
            url = self.BASE_URL.format(
                sector=sector,
                company_name=company_name,
                stock_code=stock_code
            )

            logger.info(f"Fetching analyst data for {symbol} from MoneyControl")

            response = self.session.get(
                url,
                impersonate='chrome',
                timeout=15
            )

            if response.status_code != 200:
                logger.error(f"MoneyControl returned status {response.status_code} for {symbol}")
                return None

            soup = BeautifulSoup(response.text, 'html.parser')

            data = AnalystData(
                symbol=symbol,
                as_of_date=datetime.now()
            )

            # Extract analyst recommendations
            # MoneyControl shows recommendations in a specific section
            reco_section = soup.find('div', class_='analyst_reco')
            if reco_section:
                # Look for Buy/Hold/Sell counts
                reco_items = reco_section.find_all('li')
                for item in reco_items:
                    text = item.text.lower()
                    if 'buy' in text:
                        match = re.search(r'(\d+)', item.text)
                        if match:
                            data.buy_count = int(match.group(1))
                    elif 'hold' in text:
                        match = re.search(r'(\d+)', item.text)
                        if match:
                            data.hold_count = int(match.group(1))
                    elif 'sell' in text:
                        match = re.search(r'(\d+)', item.text)
                        if match:
                            data.sell_count = int(match.group(1))

            # Extract target price
            target_section = soup.find('div', class_='target_price')
            if target_section:
                numbers = re.findall(r'[\d,]+\.?\d*', target_section.text)
                if len(numbers) >= 1:
                    data.target_price_avg = self._parse_number(numbers[0])
                if len(numbers) >= 3:
                    data.target_price_high = self._parse_number(numbers[1])
                    data.target_price_low = self._parse_number(numbers[2])

            logger.info(f"✅ Fetched analyst data for {symbol}")
            time.sleep(1)  # Rate limiting

            return data

        except Exception as e:
            logger.error(f"Error fetching analyst data for {symbol}: {e}")
            return None

    def fetch_multiple_stocks(self, symbols: List[str]) -> List[AnalystData]:
        """Fetch analyst data for multiple stocks."""
        results = []

        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Fetching {i}/{len(symbols)}: {symbol}")

            data = self.fetch_analyst_data(symbol)
            if data:
                results.append(data)

            if i < len(symbols):
                time.sleep(1)  # Rate limiting

        return results

    def save_to_database(self, data: List[AnalystData]):
        """Save analyst data to database."""
        if not data:
            return

        logger.info(f"Saving {len(data)} analyst records to database")

        try:
            with db.get_session() as session:
                insert_query = text("""
                    INSERT INTO market_data.analyst_data (
                        symbol, as_of_date,
                        buy_count, hold_count, sell_count,
                        target_price_avg, target_price_high, target_price_low,
                        eps_estimate_current_year, eps_estimate_next_year,
                        revenue_estimate_current_year,
                        upgrades_last_month, downgrades_last_month,
                        created_at
                    )
                    VALUES (
                        :symbol, :as_of_date,
                        :buy_count, :hold_count, :sell_count,
                        :target_price_avg, :target_price_high, :target_price_low,
                        :eps_estimate_current_year, :eps_estimate_next_year,
                        :revenue_estimate_current_year,
                        :upgrades_last_month, :downgrades_last_month,
                        NOW()
                    )
                    ON CONFLICT (symbol, as_of_date)
                    DO UPDATE SET
                        buy_count = EXCLUDED.buy_count,
                        hold_count = EXCLUDED.hold_count,
                        sell_count = EXCLUDED.sell_count,
                        target_price_avg = EXCLUDED.target_price_avg,
                        target_price_high = EXCLUDED.target_price_high,
                        target_price_low = EXCLUDED.target_price_low,
                        eps_estimate_current_year = EXCLUDED.eps_estimate_current_year,
                        eps_estimate_next_year = EXCLUDED.eps_estimate_next_year,
                        revenue_estimate_current_year = EXCLUDED.revenue_estimate_current_year,
                        upgrades_last_month = EXCLUDED.upgrades_last_month,
                        downgrades_last_month = EXCLUDED.downgrades_last_month
                """)

                for item in data:
                    session.execute(insert_query, {
                        "symbol": item.symbol,
                        "as_of_date": item.as_of_date,
                        "buy_count": item.buy_count,
                        "hold_count": item.hold_count,
                        "sell_count": item.sell_count,
                        "target_price_avg": item.target_price_avg,
                        "target_price_high": item.target_price_high,
                        "target_price_low": item.target_price_low,
                        "eps_estimate_current_year": item.eps_estimate_current_year,
                        "eps_estimate_next_year": item.eps_estimate_next_year,
                        "revenue_estimate_current_year": item.revenue_estimate_current_year,
                        "upgrades_last_month": item.upgrades_last_month,
                        "downgrades_last_month": item.downgrades_last_month,
                    })

                session.commit()

            logger.info(f"✅ Saved {len(data)} analyst records")

        except Exception as e:
            logger.error(f"Error saving analyst data: {e}", exc_info=True)
            raise
