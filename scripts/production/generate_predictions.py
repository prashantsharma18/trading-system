#!/usr/bin/env python3
"""
Generate daily stock predictions using trained models.

Loads trained HMM and GBDT models, generates features for all Nifty 50 stocks,
and produces buy/sell signals with predicted returns.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta
from pathlib import Path

import polars as pl

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline
from lib.features.regime import RegimeDetector
from strategies.gbdt import GBDTStrategy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def load_models(models_dir: Path):
    """Load trained models from disk."""
    logger.info("=" * 80)
    logger.info("LOADING TRAINED MODELS")
    logger.info("=" * 80)

    # Load HMM regime detector
    hmm_path = models_dir / "hmm_regime_detector.pkl"
    if not hmm_path.exists():
        logger.error(f"HMM model not found at {hmm_path}")
        return None, None

    regime_detector = RegimeDetector()
    regime_detector.load(str(hmm_path))
    logger.info(f"✅ Loaded HMM Regime Detector ({regime_detector.n_states} states)")

    # Load GBDT forecaster
    gbdt_path = models_dir / "gbdt_forecaster.pkl"
    if not gbdt_path.exists():
        logger.error(f"GBDT model not found at {gbdt_path}")
        return None, None

    # Load strategy with adjusted config for Indian markets
    config = {
        "min_price": 10.0,  # Lower minimum price for Indian stocks
        "min_volume": 100_000.0,  # Lower minimum volume
        "max_positions": 10
    }
    strategy = GBDTStrategy(config=config)
    strategy.load_model(str(gbdt_path))
    logger.info(f"✅ Loaded GBDT Forecaster ({len(strategy.feature_names)} features)")

    return regime_detector, strategy


def generate_predictions_for_nifty50(pipeline: FeaturePipeline, strategy: GBDTStrategy, prediction_date: datetime):
    """Generate predictions for all Nifty 50 stocks."""
    logger.info("\n" + "=" * 80)
    logger.info(f"GENERATING PREDICTIONS FOR {prediction_date.date()}")
    logger.info("=" * 80)

    # Get Nifty 50 symbols (you can expand this to full list)
    symbols = [
        "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
        "BHARTIARTL", "ITC", "KOTAKBANK", "LT", "AXISBANK",
        "SBIN", "HINDUNILVR", "BAJFINANCE", "ASIANPAINT", "MARUTI",
        "HCLTECH", "TITAN", "SUNPHARMA", "ULTRACEMCO", "NESTLEIND",
        "WIPRO", "ADANIPORTS", "POWERGRID", "NTPC", "ONGC",
        "TATASTEEL", "JSWSTEEL", "COALINDIA", "GRASIM", "HINDALCO",
        "BAJAJFINSV", "DRREDDY", "DIVISLAB", "CIPLA", "APOLLOHOSP",
        "SHREECEM", "EICHERMOT", "TATAMOTORS", "INDUSINDBK", "M&M",
        "BRITANNIA", "BAJAJ-AUTO", "TECHM", "BPCL", "HEROMOTOCO",
        "TATACONSUM", "ADANIENT", "SBILIFE", "HDFCLIFE", "VEDL"
    ]

    # Generate features for all stocks
    # Use last 180 days of data for feature computation
    end_date = prediction_date
    start_date = end_date - timedelta(days=180)

    logger.info(f"\nGenerating features for {len(symbols)} stocks")
    logger.info(f"Data range: {start_date.date()} to {end_date.date()}")

    # Use generate_all_features to get the complete feature set (same as training)
    logger.info("Generating complete feature set (technical + cross-asset + fundamentals + sentiment)...")

    try:
        combined_features = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            include_cross_asset=True,
            include_regime=True,
            include_fundamentals=True,
            include_analyst=True,
            include_sentiment=True
        )

        if combined_features.is_empty():
            logger.error("No features generated")
            return None

        logger.info(f"✅ Generated {len(combined_features)} rows with {len(combined_features.columns)} features")

    except Exception as e:
        logger.error(f"❌ Feature generation failed: {e}", exc_info=True)
        return None

    logger.info(f"\n✅ Total features: {len(combined_features)} rows, {len(combined_features.columns)} columns")

    # Filter to only the latest date for prediction
    # Get the latest date (cast to date for comparison)
    latest_date = combined_features.select(pl.col("time").max()).item()

    latest_features = combined_features.filter(
        pl.col("time") == latest_date
    )

    logger.info(f"\nFiltered to latest date ({latest_date.date()}): {len(latest_features)} stocks")

    # Log a sample to verify data
    if len(latest_features) > 0:
        sample = latest_features.select(["symbol", "close", "volume"]).head(5)
        logger.info(f"\nSample stocks:\n{sample}")

    # Generate signals using GBDT strategy
    logger.info("\nGenerating trading signals...")

    # Use the actual latest date from data instead of current datetime
    signals = strategy.generate_signals(latest_features, latest_date)

    if not signals:
        logger.warning("No signals generated")
        return None

    logger.info(f"\n✅ Generated {len(signals)} trading signals")

    # Print top predictions
    logger.info("\n" + "=" * 80)
    logger.info("TOP 10 STOCK PREDICTIONS")
    logger.info("=" * 80)
    logger.info(f"{'Rank':<6} {'Symbol':<15} {'Predicted Return':<18} {'Weight':<10} {'Confidence':<12}")
    logger.info("-" * 80)

    for i, signal in enumerate(signals[:10], 1):
        pred_return = signal.metadata.get('predicted_return', 0.0)
        weight = getattr(signal, 'target_weight', 0.0)  # Get target_weight
        logger.info(
            f"{i:<6} {signal.symbol:<15} {pred_return:>16.2%}  {weight:>8.2%}  {signal.confidence:>10.2%}"
        )

    logger.info("=" * 80)

    return signals


def main():
    """Generate daily predictions."""
    logger.info("=" * 80)
    logger.info("DAILY STOCK PREDICTIONS")
    logger.info("=" * 80)

    try:
        # Initialize database
        logger.info("\n1. Initializing database...")
        init_database()

        # Load models
        models_dir = Path("/app/models/saved")
        regime_detector, strategy = load_models(models_dir)

        if regime_detector is None or strategy is None:
            logger.error("Failed to load models")
            return 1

        # Create feature pipeline with regime detector
        logger.info("\n2. Creating feature pipeline...")
        pipeline = FeaturePipeline()
        pipeline.regime_detector = regime_detector

        # Generate predictions for today (with UTC timezone to match database)
        from datetime import timezone
        prediction_date = datetime.now(timezone.utc)

        logger.info(f"\n3. Generating predictions for {prediction_date.date()}...")
        signals = generate_predictions_for_nifty50(pipeline, strategy, prediction_date)

        if signals is None:
            logger.error("Failed to generate predictions")
            return 1

        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("✅ PREDICTION GENERATION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"\nGenerated {len(signals)} stock recommendations")
        logger.info(f"Prediction date: {prediction_date.date()}")
        logger.info("\nNext steps:")
        logger.info("  - Review signals and execute trades")
        logger.info("  - Set up automated daily predictions")
        logger.info("  - Connect to broker API for live trading")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Prediction generation failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
