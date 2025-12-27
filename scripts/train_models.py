#!/usr/bin/env python3
"""
Train ML models on real market data.

Trains:
1. HMM Regime Detector (Phase 1)
2. GBDT Price Forecaster (Phase 2)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta
from pathlib import Path

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline
from lib.features.regime import RegimeDetector
from lib.features.price_volume import TechnicalFeatures
from strategies.gbdt import GBDTStrategy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def train_regime_detector(pipeline: FeaturePipeline):
    """Train HMM regime detector on real data."""
    logger.info("=" * 80)
    logger.info("TRAINING HMM REGIME DETECTOR (Phase 1)")
    logger.info("=" * 80)
    
    # Load Nifty 50 index data (or use aggregate stock data)
    # For now, we'll use RELIANCE as a proxy for market regime
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # 6 months of data

    logger.info(f"Loading data from {start_date.date()} to {end_date.date()}")

    # Load OHLCV data
    df = pipeline.load_stock_data(
        symbol="RELIANCE",  # Using RELIANCE as market proxy
        start_date=start_date,
        end_date=end_date
    )

    if df.is_empty():
        logger.error("No data available for regime detection")
        return None

    logger.info(f"Loaded {len(df)} days of data")

    # Check if we have enough data for HMM training
    if len(df) < 20:
        logger.warning(f"Only {len(df)} days of data available. Consider running more backfill.")
        logger.warning("HMM training needs at least 20 days for reliable results.")

    # Compute basic features needed for HMM
    logger.info("Computing returns and volatility features...")
    df = TechnicalFeatures.calculate_returns(df, periods=[1])
    df = TechnicalFeatures.calculate_volatility(df, windows=[20])
    df = TechnicalFeatures.calculate_volume_features(df, windows=[20])

    logger.info(f"Features computed: {df.columns}")

    # Initialize and train regime detector
    # Use 3 states (Bull/Bear/Neutral)
    logger.info("Training HMM model...")
    regime_detector = RegimeDetector(n_states=3)  # Bull, Bear, Neutral
    
    regime_detector.fit(df)
    
    # Save model
    model_dir = Path("/app/models/saved")
    model_dir.mkdir(parents=True, exist_ok=True)
    
    model_path = model_dir / "hmm_regime_detector.pkl"
    regime_detector.save(str(model_path))
    
    logger.info(f"✅ HMM model trained and saved to {model_path}")
    logger.info(f"   States: {regime_detector.n_states}")
    
    return regime_detector


def train_gbdt_forecaster(pipeline: FeaturePipeline, regime_detector):
    """Train GBDT forecaster on real features."""
    logger.info("\n" + "=" * 80)
    logger.info("TRAINING GBDT FORECASTER (Phase 2)")
    logger.info("=" * 80)
    
    # For training, we need more data and multiple symbols
    # Let's use top 10 Nifty 50 stocks
    symbols = [
        "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
        "BHARTIARTL", "ITC", "KOTAKBANK", "LT", "AXISBANK"
    ]
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # 6 months for training

    logger.info(f"Loading features for {len(symbols)} stocks")
    logger.info(f"Date range: {start_date.date()} to {end_date.date()}")

    # Generate ALL features (technical + cross-asset + fundamentals + sentiment)
    logger.info("Generating complete feature set (technical, cross-asset, fundamentals, sentiment)...")

    try:
        features_df = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            include_cross_asset=True,
            include_regime=True,
            include_fundamentals=True,
            include_analyst=True,
            include_sentiment=True
        )

        if features_df.is_empty():
            logger.error("No features generated")
            return None

        logger.info(f"✅ Generated {len(features_df)} rows with {len(features_df.columns)} features")
        logger.info(f"   Stocks: {len(symbols)}")

        all_features = [features_df]

    except Exception as e:
        logger.error(f"❌ Feature generation failed: {e}", exc_info=True)
        return None
    
    if not all_features:
        logger.error("No features generated for any symbol")
        return None
    
    # Combine all features
    import polars as pl
    combined_features = pl.concat(all_features)
    
    logger.info(f"\n✅ Total features: {len(combined_features)} rows, {len(combined_features.columns)} columns")
    
    # Initialize GBDT strategy
    config = {
        "forecast_horizon": 5,  # Predict 5-day returns
        "top_pct": 0.20,
        "max_positions": 10,
    }
    
    strategy = GBDTStrategy(config=config)
    
    # Train model
    logger.info("\nTraining GBDT model...")
    logger.info("This may take a few minutes...")

    success = strategy.train_model(df=combined_features)

    if not success:
        logger.error("GBDT training failed")
        return None

    # Save model
    model_dir = Path("/app/models/saved")
    model_path = model_dir / "gbdt_forecaster.pkl"

    strategy.save_model(str(model_path))

    logger.info(f"\n✅ GBDT model trained and saved to {model_path}")
    logger.info(f"   Features used: {len(strategy.feature_names)}")

    return strategy


def main():
    """Train all models."""
    logger.info("=" * 80)
    logger.info("MODEL TRAINING PIPELINE")
    logger.info("=" * 80)
    
    try:
        # Initialize database
        logger.info("\n1. Initializing database...")
        init_database()
        
        # Create feature pipeline
        logger.info("\n2. Creating feature pipeline...")
        pipeline = FeaturePipeline()
        
        # Train HMM regime detector
        logger.info("\n3. Training HMM Regime Detector...")
        regime_detector = train_regime_detector(pipeline)
        
        if regime_detector is None:
            logger.error("Failed to train HMM model")
            return 1
        
        # Update pipeline with regime detector
        pipeline.regime_detector = regime_detector
        
        # Train GBDT forecaster
        logger.info("\n4. Training GBDT Forecaster...")
        gbdt_strategy = train_gbdt_forecaster(pipeline, regime_detector)
        
        if gbdt_strategy is None:
            logger.error("Failed to train GBDT model")
            return 1
        
        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("✅ MODEL TRAINING COMPLETE")
        logger.info("=" * 80)
        logger.info("\nTrained models:")
        logger.info("  1. HMM Regime Detector: /app/models/saved/hmm_regime_detector.pkl")
        logger.info("  2. GBDT Forecaster: /app/models/saved/gbdt_forecaster.pkl")
        logger.info("\nNext steps:")
        logger.info("  - Run daily predictions")
        logger.info("  - Set up automated retraining")
        logger.info("  - Deploy for live trading")
        logger.info("=" * 80)
        
        return 0
    
    except Exception as e:
        logger.error(f"\n❌ Training failed: {e}", exc_info=True)
        return 1
    
    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
