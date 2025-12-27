#!/usr/bin/env python3
"""
Cross-asset data ingestion.

Fetches data for:
- Nifty 50 Index (^NSEI)
- USD/INR (USDINR=X)
- India VIX (^INDIAVIX)
- Gold (GC=F)
- Crude Oil (CL=F)
- S&P 500 (^GSPC) for global sentiment

All data is fetched from Yahoo Finance (free).
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional
from dataclasses import dataclass

import polars as pl
from curl_cffi import requests as curl_requests

from lib.database import db, text

logger = logging.getLogger(__name__)


@dataclass
class CrossAssetData:
    """Cross-asset data point."""
    time: datetime
    asset: str  # Asset identifier (e.g., 'NIFTY50', 'USDINR', 'VIX')
    price: float
    volume: Optional[int] = None


class CrossAssetFetcher:
    """
    Fetch cross-asset data from Yahoo Finance.

    Uses curl_cffi with Chrome impersonation to bypass anti-bot protection.
    """

    # Yahoo Finance symbols for cross-asset data
    ASSETS = {
        "NIFTY50": "^NSEI",         # Nifty 50 Index
        "USDINR": "USDINR=X",        # USD/INR currency pair
        "INDIAVIX": "^INDIAVIX",     # India VIX
        "GOLD": "GC=F",              # Gold futures
        "CRUDE": "CL=F",             # Crude oil futures
        "SPX": "^GSPC",              # S&P 500 (global sentiment)
    }

    def __init__(self):
        """Initialize cross-asset fetcher."""
        self.session = curl_requests.Session()

    def fetch_asset_history(self,
                           yahoo_symbol: str,
                           start_date: datetime,
                           end_date: datetime) -> Optional[pl.DataFrame]:
        """
        Fetch historical data for a single asset from Yahoo Finance.

        Args:
            yahoo_symbol: Yahoo Finance symbol (e.g., '^NSEI')
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with time, price, volume columns
        """
        try:
            # Convert dates to Unix timestamps
            start_ts = int(start_date.timestamp())
            end_ts = int(end_date.timestamp())

            url = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
            url = url.format(symbol=yahoo_symbol)

            params = {
                "period1": start_ts,
                "period2": end_ts,
                "interval": "1d",
                "includeAdjustedClose": "true"
            }

            logger.info(f"Fetching {yahoo_symbol} from {start_date.date()} to {end_date.date()}")

            # Use curl_cffi with Chrome impersonation
            response = self.session.get(
                url,
                params=params,
                impersonate='chrome',
                timeout=10
            )

            if response.status_code != 200:
                logger.error(f"Yahoo Finance returned status {response.status_code} for {yahoo_symbol}")
                return None

            data = response.json()

            # Parse response
            chart = data.get('chart', {})
            result = chart.get('result', [])

            if not result:
                logger.warning(f"No data returned for {yahoo_symbol}")
                return None

            result = result[0]

            # Extract timestamps and prices
            timestamps = result.get('timestamp', [])
            indicators = result.get('indicators', {})
            quote = indicators.get('quote', [{}])[0]

            close_prices = quote.get('close', [])
            volumes = quote.get('volume', [])

            if not timestamps or not close_prices:
                logger.warning(f"No price data for {yahoo_symbol}")
                return None

            # Create DataFrame
            df = pl.DataFrame({
                'time': [datetime.fromtimestamp(ts) for ts in timestamps],
                'price': [float(p) if p is not None else None for p in close_prices],
                'volume': [int(v) if v is not None else None for v in volumes]
            })

            # Remove rows with null prices
            df = df.filter(pl.col('price').is_not_null())

            logger.info(f"✅ Fetched {len(df)} rows for {yahoo_symbol}")

            return df

        except Exception as e:
            logger.error(f"Error fetching {yahoo_symbol}: {e}")
            return None

    def fetch_all_assets(self,
                        start_date: datetime,
                        end_date: datetime) -> List[CrossAssetData]:
        """
        Fetch all cross-asset data.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of CrossAssetData objects
        """
        all_data = []

        for asset_name, yahoo_symbol in self.ASSETS.items():
            logger.info(f"Fetching {asset_name} ({yahoo_symbol})")

            df = self.fetch_asset_history(yahoo_symbol, start_date, end_date)

            if df is None or df.is_empty():
                logger.warning(f"No data for {asset_name}")
                continue

            # Convert to CrossAssetData objects
            for row in df.iter_rows(named=True):
                data_point = CrossAssetData(
                    time=row['time'],
                    asset=asset_name,
                    price=row['price'],
                    volume=row.get('volume')
                )
                all_data.append(data_point)

        logger.info(f"✅ Fetched {len(all_data)} total cross-asset data points")

        return all_data

    def save_to_database(self, data: List[CrossAssetData]):
        """
        Save cross-asset data to database.

        Args:
            data: List of CrossAssetData objects
        """
        if not data:
            logger.warning("No data to save")
            return

        logger.info(f"Saving {len(data)} cross-asset data points to database")

        try:
            with db.get_session() as session:
                # Insert data (using UPSERT to handle duplicates)
                insert_query = text("""
                    INSERT INTO market_data.cross_asset (time, asset, price, volume, created_at)
                    VALUES (:time, :asset, :price, :volume, NOW())
                    ON CONFLICT (asset, time)
                    DO UPDATE SET
                        price = EXCLUDED.price,
                        volume = EXCLUDED.volume
                """)

                for item in data:
                    session.execute(
                        insert_query,
                        {
                            "time": item.time,
                            "asset": item.asset,
                            "price": item.price,
                            "volume": item.volume
                        }
                    )

                session.commit()

            logger.info(f"✅ Saved {len(data)} cross-asset data points")

        except Exception as e:
            logger.error(f"Error saving cross-asset data: {e}", exc_info=True)
            raise


def backfill_cross_asset_data(start_date: datetime,
                               end_date: datetime) -> int:
    """
    Backfill cross-asset historical data.

    Args:
        start_date: Start date
        end_date: End date

    Returns:
        Number of data points ingested
    """
    logger.info("=" * 80)
    logger.info("CROSS-ASSET DATA BACKFILL")
    logger.info("=" * 80)
    logger.info(f"Date range: {start_date.date()} to {end_date.date()}")

    fetcher = CrossAssetFetcher()

    # Fetch all assets
    data = fetcher.fetch_all_assets(start_date, end_date)

    if not data:
        logger.error("No cross-asset data fetched")
        return 0

    # Save to database
    fetcher.save_to_database(data)

    logger.info("=" * 80)
    logger.info(f"✅ Cross-asset backfill complete: {len(data)} data points")
    logger.info("=" * 80)

    return len(data)
