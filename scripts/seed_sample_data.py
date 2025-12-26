#!/usr/bin/env python3
"""
Seed sample historical data for development and testing.

This script generates realistic sample data for:
1. NSE stocks (OHLCV data)
2. Cross-asset data (USD/INR, Gold, etc.)

Use this when live data sources are unavailable, to proceed with Phase 2 development.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
import random
import numpy as np

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import polars as pl
from lib.config import get_settings
from lib.database import init_database, db, text

# Seed for reproducibility
np.random.seed(42)
random.seed(42)

def generate_stock_ohlcv(symbol: str, start_date: datetime, end_date: datetime,
                         initial_price: float = 100.0) -> pl.DataFrame:
    """
    Generate realistic OHLCV data for a stock using geometric Brownian motion.

    Args:
        symbol: Stock symbol
        start_date: Start date
        end_date: End date
        initial_price: Starting price

    Returns:
        Polars DataFrame with OHLCV data
    """
    # Parameters for price simulation
    mu = 0.0002  # Daily drift (slight upward trend)
    sigma = 0.02  # Daily volatility (2%)

    # Generate trading days (skip weekends)
    dates = []
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:  # Monday to Friday
            dates.append(current)
        current += timedelta(days=1)

    n_days = len(dates)

    # Generate close prices using geometric Brownian motion
    returns = np.random.normal(mu, sigma, n_days)
    prices = initial_price * np.exp(np.cumsum(returns))

    # Generate OHLC from close prices
    data = []
    for i, (date, close) in enumerate(zip(dates, prices)):
        # Add some intraday volatility
        daily_range = close * random.uniform(0.01, 0.03)  # 1-3% daily range

        high = close + random.uniform(0, daily_range)
        low = close - random.uniform(0, daily_range)
        open_price = random.uniform(low, high)

        # Ensure OHLC relationships
        high = max(high, open_price, close)
        low = min(low, open_price, close)

        # Generate volume (higher volume on higher price changes)
        price_change = abs(returns[i])
        base_volume = random.randint(100000, 1000000)
        volume = int(base_volume * (1 + price_change * 10))

        # Delivery volume is typically 20-50% of total volume
        delivery_volume = int(volume * random.uniform(0.2, 0.5))

        data.append({
            "time": date,
            "symbol": symbol,
            "open": round(open_price, 2),
            "high": round(high, 2),
            "low": round(low, 2),
            "close": round(close, 2),
            "volume": volume,
            "delivery_volume": delivery_volume
        })

    return pl.DataFrame(data)


def generate_cross_asset_data(asset: str, start_date: datetime, end_date: datetime,
                               initial_price: float = 100.0) -> pl.DataFrame:
    """
    Generate realistic price data for cross-assets.

    Args:
        asset: Asset name (USDINR, GOLD, etc.)
        start_date: Start date
        end_date: End date
        initial_price: Starting price

    Returns:
        Polars DataFrame with time, asset, price
    """
    # Different volatility for different assets
    volatility_map = {
        "USDINR": 0.003,  # Currency is less volatile
        "GOLD": 0.01,
        "CRUDE": 0.02,
        "SPX": 0.01,
        "NIFTY50": 0.012,
        "VIX": 0.05  # VIX is very volatile
    }

    sigma = volatility_map.get(asset, 0.01)
    mu = 0.0001  # Slight upward drift

    # Generate all dates (including weekends for cross-assets)
    dates = []
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:  # Monday to Friday only
            dates.append(current)
        current += timedelta(days=1)

    n_days = len(dates)

    # Generate prices
    returns = np.random.normal(mu, sigma, n_days)
    prices = initial_price * np.exp(np.cumsum(returns))

    data = []
    for date, price in zip(dates, prices):
        data.append({
            "time": date,
            "asset": asset,
            "price": round(price, 4)
        })

    return pl.DataFrame(data)


def load_nse_data(start_date: datetime, end_date: datetime, n_stocks: int = 50):
    """
    Generate and load sample NSE stock data.

    Args:
        start_date: Start date
        end_date: End date
        n_stocks: Number of stocks to generate
    """
    print(f"\nGenerating NSE OHLCV data for {n_stocks} stocks...")
    print(f"Date range: {start_date.date()} to {end_date.date()}")

    # Popular NSE stocks with realistic initial prices
    stocks = [
        ("RELIANCE", 2500), ("TCS", 3500), ("HDFCBANK", 1600), ("INFY", 1400),
        ("ICICIBANK", 950), ("HINDUNILVR", 2400), ("ITC", 420), ("SBIN", 580),
        ("BHARTIARTL", 850), ("KOTAKBANK", 1750), ("LT", 3200), ("AXISBANK", 1050),
        ("ASIANPAINT", 2900), ("MARUTI", 10500), ("TITAN", 3100), ("SUNPHARMA", 1150),
        ("BAJFINANCE", 6500), ("WIPRO", 450), ("ULTRACEMCO", 8500), ("NESTLEIND", 22000),
        ("ONGC", 180), ("NTPC", 210), ("POWERGRID", 245), ("COALINDIA", 280),
        ("TATASTEEL", 135), ("JSWSTEEL", 780), ("HINDALCO", 520), ("VEDL", 360),
        ("ADANIPORTS", 720), ("INDUSINDBK", 1380), ("BAJAJFINSV", 1550), ("HCLTECH", 1280),
        ("TECHM", 1150), ("DRREDDY", 5200), ("CIPLA", 1340), ("DIVISLAB", 3650),
        ("EICHERMOT", 3580), ("HEROMOTOCO", 3250), ("TATAMOTORS", 620), ("M&M", 1450),
        ("APOLLOHOSP", 5100), ("BRITANNIA", 4750), ("PIDILITIND", 2680), ("DABUR", 540),
        ("GODREJCP", 980), ("MARICO", 520), ("COLPAL", 2150), ("HAVELLS", 1380),
        ("SIEMENS", 3650), ("ABB", 4250)
    ][:n_stocks]

    all_data = []

    for i, (symbol, initial_price) in enumerate(stocks, 1):
        print(f"  {i}/{n_stocks}: Generating {symbol}...", end="\r")
        df = generate_stock_ohlcv(symbol, start_date, end_date, initial_price)
        all_data.append(df)

    print(f"\n  Generated {n_stocks} stocks successfully")

    # Combine all data
    combined_df = pl.concat(all_data)

    print(f"  Total rows: {len(combined_df):,}")

    # Load to database
    print("  Loading to database...")

    try:
        with db.get_session() as session:
            records = combined_df.to_dicts()

            query = text("""
                INSERT INTO raw_data.ohlcv (
                    time, symbol, open, high, low, close, volume, delivery_volume
                ) VALUES (
                    :time, :symbol, :open, :high, :low, :close, :volume, :delivery_volume
                )
                ON CONFLICT (time, symbol)
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume,
                    delivery_volume = EXCLUDED.delivery_volume
            """)

            session.execute(query, records)
            session.commit()

            print(f"  ✅ Loaded {len(records):,} rows to raw_data.ohlcv")

    except Exception as e:
        print(f"  ❌ Error loading to database: {e}")
        raise


def load_cross_asset_data(start_date: datetime, end_date: datetime):
    """
    Generate and load sample cross-asset data.

    Args:
        start_date: Start date
        end_date: End date
    """
    print(f"\nGenerating cross-asset data...")
    print(f"Date range: {start_date.date()} to {end_date.date()}")

    # Cross-assets with realistic initial prices
    assets = [
        ("USDINR", 83.0),
        ("GOLD", 59000.0),  # Gold per 10g in INR
        ("CRUDE", 6500.0),   # Brent crude in INR
        ("SPX", 4500.0),     # S&P 500 index
        ("NIFTY50", 19500.0),  # Nifty 50 index
        ("VIX", 15.0),       # VIX volatility index
    ]

    all_data = []

    for asset, initial_price in assets:
        print(f"  Generating {asset}...")
        df = generate_cross_asset_data(asset, start_date, end_date, initial_price)
        all_data.append(df)

    # Combine all data
    combined_df = pl.concat(all_data)

    print(f"  Total rows: {len(combined_df):,}")

    # Load to database
    print("  Loading to database...")

    try:
        with db.get_session() as session:
            records = combined_df.to_dicts()

            query = text("""
                INSERT INTO raw_data.cross_asset (
                    time, asset, price
                ) VALUES (
                    :time, :asset, :price
                )
                ON CONFLICT (time, asset)
                DO UPDATE SET
                    price = EXCLUDED.price
            """)

            session.execute(query, records)
            session.commit()

            print(f"  ✅ Loaded {len(records):,} rows to raw_data.cross_asset")

    except Exception as e:
        print(f"  ❌ Error loading to database: {e}")
        raise


def verify_data():
    """Verify that data was loaded correctly."""
    print("\n" + "=" * 80)
    print("Verifying Loaded Data")
    print("=" * 80)

    try:
        with db.get_session() as session:
            # Check NSE data
            nse_query = text("""
                SELECT COUNT(*) as count,
                       MIN(time) as min_date,
                       MAX(time) as max_date,
                       COUNT(DISTINCT symbol) as symbols
                FROM raw_data.ohlcv
            """)
            nse_result = session.execute(nse_query).fetchone()

            print("\nNSE OHLCV Data:")
            print(f"  Total Rows: {nse_result[0]:,}")
            print(f"  Date Range: {nse_result[1]} to {nse_result[2]}")
            print(f"  Unique Symbols: {nse_result[3]}")

            # Check cross-asset data
            cross_query = text("""
                SELECT COUNT(*) as count,
                       MIN(time) as min_date,
                       MAX(time) as max_date,
                       COUNT(DISTINCT asset) as assets
                FROM raw_data.cross_asset
            """)
            cross_result = session.execute(cross_query).fetchone()

            print("\nCross-Asset Data:")
            print(f"  Total Rows: {cross_result[0]:,}")
            print(f"  Date Range: {cross_result[1]} to {cross_result[2]}")
            print(f"  Unique Assets: {cross_result[3]}")

            # Sample data
            sample_query = text("""
                SELECT symbol, time, open, high, low, close, volume
                FROM raw_data.ohlcv
                ORDER BY time DESC, volume DESC
                LIMIT 5
            """)
            sample_results = session.execute(sample_query).fetchall()

            print("\nSample NSE Data (Latest 5 rows by volume):")
            print("-" * 100)
            print(f"{'Symbol':<12} {'Date':<12} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>12}")
            print("-" * 100)

            for row in sample_results:
                symbol, time, open_p, high, low, close, volume = row
                print(f"{symbol:<12} {str(time.date()):<12} {open_p:>10.2f} {high:>10.2f} {low:>10.2f} {close:>10.2f} {volume:>12,}")

    except Exception as e:
        print(f"Error verifying data: {e}")


def main():
    """Main function."""
    print("=" * 80)
    print("Sample Data Seeding Script")
    print("=" * 80)
    print("\nThis script generates realistic sample data for development.")
    print("Use this when live data sources (NSE, Yahoo Finance) are unavailable.\n")

    # Initialize database
    print("Initializing database connection...")
    settings = get_settings()
    init_database()
    print(f"Connected to: {settings.environment} environment\n")

    # Date range: Last 2 years of data
    end_date = datetime(2024, 12, 20)
    start_date = datetime(2023, 1, 1)

    print(f"Generating data from {start_date.date()} to {end_date.date()}")
    print(f"This will create ~2 years of historical data\n")

    try:
        # Load NSE data (50 popular stocks)
        load_nse_data(start_date, end_date, n_stocks=50)

        # Load cross-asset data
        load_cross_asset_data(start_date, end_date)

        # Verify data
        verify_data()

        print("\n" + "=" * 80)
        print("✅ SUCCESS! Sample data has been loaded")
        print("=" * 80)
        print("\nYou can now proceed to Phase 2 (Feature Engineering & Strategies)")
        print("The data ingestion pipeline works - live APIs can be fixed later.\n")

        return 0

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
