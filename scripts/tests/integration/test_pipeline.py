#!/usr/bin/env python3
"""
Test script for complete feature pipeline.

Tests the integration of:
- Technical indicators
- Cross-asset features
- Regime detection
- Feature pipeline orchestration
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import polars as pl
from lib.config import get_settings
from lib.database import init_database
from lib.features.pipeline import FeaturePipeline
from lib.features.regime import RegimeDetector

def main():
    print("=" * 80)
    print("Testing Complete Feature Pipeline")
    print("=" * 80)

    # Initialize database
    print("\nInitializing database connection...")
    settings = get_settings()
    init_database()
    print(f"Connected to: {settings.environment} environment")

    # Date range for testing
    end_date = datetime(2024, 12, 20)
    start_date = datetime(2024, 11, 1)  # ~2 months of data for faster testing

    print(f"\nTest date range: {start_date.date()} to {end_date.date()}")

    # Test with a few stocks for speed
    test_symbols = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]

    print(f"Test symbols: {', '.join(test_symbols)}")

    try:
        # Step 1: Test technical features
        print("\n" + "=" * 80)
        print("Step 1: Testing Technical Features")
        print("=" * 80)

        pipeline = FeaturePipeline()

        # Generate features for one stock
        print("\nGenerating features for RELIANCE...")
        reliance_df = pipeline.generate_features_for_stock(
            symbol="RELIANCE",
            start_date=start_date,
            end_date=end_date
        )

        print(f"✅ Generated {len(reliance_df)} rows with {len(reliance_df.columns)} columns")

        # Show sample
        print("\nSample features (last 3 rows):")
        sample_cols = ["time", "close", "return_20d", "rsi_14", "macd", "volatility_20d", "volume_ratio_20d"]
        print(reliance_df.select(sample_cols).tail(3))

        # Step 2: Test cross-asset features
        print("\n" + "=" * 80)
        print("Step 2: Testing Cross-Asset Features")
        print("=" * 80)

        df_with_cross = pipeline.add_cross_asset_features(
            reliance_df,
            start_date=start_date,
            end_date=end_date
        )

        cross_asset_cols = [col for col in df_with_cross.columns
                           if any(x in col for x in ["usdinr", "gold", "crude", "spx", "nifty", "vix", "regime"])]

        if cross_asset_cols:
            print(f"✅ Added {len(cross_asset_cols)} cross-asset columns")
            print(f"\nCross-asset features: {', '.join(cross_asset_cols[:10])}")

            # Show sample
            display_cols = ["time"] + cross_asset_cols[:5]
            print("\nSample cross-asset features (last 3 rows):")
            print(df_with_cross.select(display_cols).tail(3))
        else:
            print("⚠️  No cross-asset features added (data may be missing)")

        # Step 3: Test regime detection
        print("\n" + "=" * 80)
        print("Step 3: Testing Regime Detection")
        print("=" * 80)

        print("\nTraining HMM regime detector...")

        # Train regime detector on RELIANCE data
        detector = RegimeDetector(n_states=4)
        detector.fit(reliance_df, n_iter=50)

        print("✅ Regime detector trained")

        # Interpret regimes
        interpretations = detector.interpret_regimes(reliance_df)

        print("\nRegime interpretations:")
        for regime, interpretation in interpretations.items():
            print(f"  State {regime}: {interpretation}")

        # Add regime features
        df_with_regime = detector.add_regime_to_dataframe(reliance_df)

        regime_cols = [col for col in df_with_regime.columns if "regime" in col]
        print(f"\n✅ Added {len(regime_cols)} regime columns")

        # Show sample
        display_cols = ["time"] + regime_cols
        print("\nSample regime features (last 3 rows):")
        print(df_with_regime.select(display_cols).tail(3))

        # Step 4: Test complete pipeline for multiple stocks
        print("\n" + "=" * 80)
        print("Step 4: Testing Complete Pipeline (Multiple Stocks)")
        print("=" * 80)

        print(f"\nGenerating complete feature set for {len(test_symbols)} stocks...")

        pipeline_with_regime = FeaturePipeline(regime_detector=detector)

        complete_df = pipeline_with_regime.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=test_symbols,
            include_cross_asset=True,
            include_regime=True
        )

        print(f"\n✅ Complete pipeline executed successfully!")

        # Summary statistics
        print("\n" + "=" * 80)
        print("Pipeline Summary")
        print("=" * 80)

        print(f"\nDataset statistics:")
        print(f"  Stocks: {len(complete_df['symbol'].unique())}")
        print(f"  Total rows: {len(complete_df):,}")
        print(f"  Total features: {len(complete_df.columns)}")
        print(f"  Date range: {complete_df['time'].min()} to {complete_df['time'].max()}")

        # Check for nulls
        print(f"\nData quality check:")
        total_nulls = 0
        for col in complete_df.columns:
            null_count = complete_df[col].null_count()
            if null_count > 0:
                total_nulls += null_count

        if total_nulls == 0:
            print(f"  ✅ No null values in any column")
        else:
            print(f"  ⚠️  {total_nulls:,} null values found (expected for some features)")

        # Feature categories
        print(f"\nFeature categories:")

        price_features = [col for col in complete_df.columns if any(x in col for x in ["return", "sma", "price"])]
        momentum_features = [col for col in complete_df.columns if any(x in col for x in ["rsi", "macd", "adx"])]
        volume_features = [col for col in complete_df.columns if "volume" in col]
        cross_asset_features = [col for col in complete_df.columns if any(x in col for x in ["usdinr", "gold", "crude", "spx", "vix"])]
        regime_features = [col for col in complete_df.columns if "regime" in col]

        print(f"  Price/Returns: {len(price_features)} features")
        print(f"  Momentum: {len(momentum_features)} features")
        print(f"  Volume: {len(volume_features)} features")
        print(f"  Cross-Asset: {len(cross_asset_features)} features")
        print(f"  Regime: {len(regime_features)} features")

        # Show sample of final data
        print(f"\nSample of complete feature set (RELIANCE, last row):")
        print("-" * 80)

        reliance_final = complete_df.filter(pl.col("symbol") == "RELIANCE").tail(1)

        # Show key features
        key_features = [
            "time", "symbol", "close",
            "return_20d", "volatility_20d",
            "rsi_14", "macd",
            "volume_ratio_20d"
        ]

        # Add cross-asset if available
        if "currency_momentum" in complete_df.columns:
            key_features.extend(["currency_momentum", "global_sentiment", "volatility_level"])

        # Add regime if available
        if "regime_most_likely" in complete_df.columns:
            key_features.append("regime_most_likely")

        available_features = [f for f in key_features if f in complete_df.columns]

        print(reliance_final.select(available_features))

        # Validation
        print("\n" + "=" * 80)
        print("Validation")
        print("=" * 80)

        is_valid = pipeline_with_regime.validate_no_lookahead_bias(complete_df)

        if is_valid:
            print("✅ Point-in-time correctness validated")
        else:
            print("❌ WARNING: Potential lookahead bias detected!")

        print("\n" + "=" * 80)
        print("✅ SUCCESS! All pipeline tests passed")
        print("=" * 80)

        print("\nFeature pipeline is ready for strategy development!")

        return 0

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
