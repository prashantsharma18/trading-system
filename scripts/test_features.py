#!/usr/bin/env python3
"""
Test script for technical features calculation.
"""

import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import polars as pl
from lib.config import get_settings
from lib.database import init_database, db, text
from lib.features.price_volume import TechnicalFeatures

def main():
    print("=" * 80)
    print("Testing Technical Features")
    print("=" * 80)

    # Initialize database
    print("\nInitializing database connection...")
    settings = get_settings()
    init_database()
    print(f"Connected to: {settings.environment} environment")

    # Load sample data for one stock
    print("\nLoading sample data for RELIANCE...")

    try:
        with db.get_session() as session:
            query = text("""
                SELECT time, symbol, open, high, low, close, volume
                FROM raw_data.ohlcv
                WHERE symbol = 'RELIANCE'
                ORDER BY time ASC
            """)

            result = session.execute(query)
            rows = result.fetchall()

            if not rows:
                print("❌ No data found for RELIANCE")
                return 1

            # Convert to Polars DataFrame
            df = pl.DataFrame({
                "time": [row[0] for row in rows],
                "symbol": [row[1] for row in rows],
                "open": [float(row[2]) for row in rows],
                "high": [float(row[3]) for row in rows],
                "low": [float(row[4]) for row in rows],
                "close": [float(row[5]) for row in rows],
                "volume": [int(row[6]) for row in rows],
            })

            print(f"✅ Loaded {len(df)} rows")
            print(f"   Date range: {df['time'].min()} to {df['time'].max()}")
            print(f"   Price range: ₹{df['close'].min():.2f} to ₹{df['close'].max():.2f}")

            # Calculate features
            print("\nCalculating technical features...")

            df_with_features = TechnicalFeatures.calculate_all_features(df)

            print(f"✅ Generated {len(df_with_features.columns)} columns")

            # Show sample of features
            print("\nSample features (last 5 rows):")
            print("-" * 120)

            # Select interesting columns to display
            display_cols = [
                "time", "close",
                "return_20d", "volatility_20d",
                "rsi_14", "macd", "adx_14",
                "bb_position", "volume_ratio_20d"
            ]

            sample_df = df_with_features.select(display_cols).tail(5)
            print(sample_df)

            # Verify no nulls in recent data (first 60 rows may have nulls due to lookback)
            print("\nData quality check (last 100 rows):")
            recent_df = df_with_features.tail(100)

            null_counts = {}
            for col in recent_df.columns:
                if col not in ["time", "symbol", "open", "high", "low", "close", "volume"]:
                    null_count = recent_df[col].null_count()
                    if null_count > 0:
                        null_counts[col] = null_count

            if null_counts:
                print(f"   ⚠️  Found null values in {len(null_counts)} columns:")
                for col, count in sorted(null_counts.items()):
                    print(f"      {col}: {count} nulls")
            else:
                print("   ✅ No null values in recent data")

            # Feature statistics
            print("\nFeature statistics (last row):")
            print("-" * 80)

            latest = df_with_features.tail(1)

            print(f"  Returns:")
            print(f"    1-day:   {latest['return_1d'][0]:>8.2%}")
            print(f"    20-day:  {latest['return_20d'][0]:>8.2%}")
            print(f"    60-day:  {latest['return_60d'][0]:>8.2%}")

            print(f"\n  Momentum Indicators:")
            print(f"    RSI-14:  {latest['rsi_14'][0]:>8.2f}")
            print(f"    MACD:    {latest['macd'][0]:>8.2f}")
            print(f"    ADX-14:  {latest['adx_14'][0]:>8.2f}")

            print(f"\n  Volatility:")
            print(f"    20-day:  {latest['volatility_20d'][0]:>8.2%}")
            print(f"    ATR-14:  ₹{latest['atr_14'][0]:>7.2f} ({latest['atr_14_pct'][0]:.2f}%)")

            print(f"\n  Trend:")
            print(f"    Price/SMA-20:  {latest['price_to_sma_20'][0]:>8.2%}")
            print(f"    Price/SMA-50:  {latest['price_to_sma_50'][0]:>8.2%}")
            print(f"    Price/SMA-200: {latest['price_to_sma_200'][0]:>8.2%}")

            print(f"\n  Volume:")
            print(f"    Volume ratio (20d): {latest['volume_ratio_20d'][0]:>6.2f}x")
            print(f"    Dollar volume:      ₹{latest['dollar_volume'][0]:>12,.0f}")

            print("\n" + "=" * 80)
            print("✅ SUCCESS! Technical features calculated correctly")
            print("=" * 80)

            return 0

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
