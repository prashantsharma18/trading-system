#!/usr/bin/env python3
"""
Generate Stock Predictions Using Trained GBDT Model.

This script loads a trained model from MLflow and generates buy signals
for the best predicted stocks.

Usage:
    # Use production model
    python scripts/inference/get_stock_predictions.py

    # Use specific model version
    python scripts/inference/get_stock_predictions.py --model-name gbdt_nifty100 --stage Staging

    # Get predictions for specific date
    python scripts/inference/get_stock_predictions.py --date 2024-12-30
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
from datetime import datetime, timedelta
from pathlib import Path
import argparse

import polars as pl

from strategies.gbdt import GBDTStrategy
from lib.features.pipeline import FeaturePipeline
from lib.config.liquidity_filter import LiquidityFilter
from lib.data_sources.nse_data_fetcher import NSEDataFetcher
from lib.database import init_database, close_database

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def generate_predictions(
    model_name: str = "gbdt_nifty500",
    stage: str = "Production",
    prediction_date: datetime = None,
    top_n: int = 20
):
    """
    Generate stock predictions using trained model.

    Args:
        model_name: MLflow model name (e.g., "gbdt_nifty500", "gbdt_nifty100")
        stage: "Production", "Staging", or version number
        prediction_date: Date to generate predictions for (default: today)
        top_n: Number of top stocks to return

    Returns:
        DataFrame with top predicted stocks
    """
    logger.info("=" * 80)
    logger.info("STOCK PREDICTION GENERATION")
    logger.info("=" * 80)
    logger.info(f"Model: {model_name} ({stage})")
    logger.info(f"Prediction Date: {prediction_date or 'Latest'}")
    logger.info(f"Top N Stocks: {top_n}")
    logger.info("=" * 80)

    # Initialize database
    init_database()

    # Set prediction date
    if prediction_date is None:
        prediction_date = datetime.now()

    # Step 1: Load trained model from MLflow
    logger.info(f"\n[1/4] Loading model from MLflow Registry...")
    logger.info(f"      Model: models:/{model_name}/{stage}")

    try:
        strategy = GBDTStrategy.load_from_mlflow_registry(
            model_name=model_name,
            stage=stage
        )
        logger.info(f"      ✅ Model loaded successfully")
        logger.info(f"      Model expects: {len(strategy.feature_names)} features")
        logger.info(f"      First 10: {', '.join(strategy.feature_names[:10])}")
    except Exception as e:
        logger.error(f"      ❌ Failed to load model: {e}")
        logger.error(f"\n      Check if model exists in MLflow:")
        logger.error(f"      - Open http://localhost:5000")
        logger.error(f"      - Go to Models → {model_name}")
        logger.error(f"      - Verify {stage} version exists")
        close_database()
        return None

    # Step 2: Get stock universe
    logger.info(f"\n[2/4] Loading stock universe...")

    # Determine universe from model name
    if "nifty500" in model_name.lower():
        universe_name = "nifty500"
        liquidity_filter = LiquidityFilter()
        symbols = liquidity_filter.get_liquid_stocks(
            index_name='NIFTY 500',
            top_n=250,
            min_volume=100_000,
            min_market_cap=1000
        )
        logger.info(f"      Universe: Nifty 500 (Top 250 liquid stocks)")
    elif "nifty100" in model_name.lower():
        universe_name = "nifty100"
        nse_fetcher = NSEDataFetcher()
        symbols = nse_fetcher.get_nifty100_symbols()
        logger.info(f"      Universe: Nifty 100")
    else:
        logger.error(f"      ❌ Unknown universe in model name: {model_name}")
        close_database()
        return None

    logger.info(f"      Symbols: {len(symbols)} stocks")

    # Step 3: Generate features
    logger.info(f"\n[3/4] Generating features for prediction...")

    # Use last 365 days of data to compute features
    end_date = prediction_date
    start_date = end_date - timedelta(days=365)

    pipeline = FeaturePipeline()

    try:
        features_df = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            include_cross_asset=True,
            include_regime=True,
            include_fundamentals=True
        )

        if features_df.is_empty():
            logger.error("      ❌ No features generated")
            close_database()
            return None

        logger.info(f"      ✅ Features generated: {features_df.shape}")
        logger.info(f"      Feature columns: {len(features_df.columns)} ({', '.join(features_df.columns[:10])}...)")

        # Filter to prediction date (latest available)
        # In production, this would be the most recent trading day
        latest_date = features_df["time"].max()
        features_latest = features_df.filter(pl.col("time") == latest_date)

        logger.info(f"      Latest data date: {latest_date}")
        logger.info(f"      Stocks with features: {len(features_latest)}")
        logger.info(f"      Features in latest: {len(features_latest.columns)}")

    except Exception as e:
        logger.error(f"      ❌ Feature generation failed: {e}")
        close_database()
        return None

    # Step 4: Generate predictions
    logger.info(f"\n[4/4] Generating predictions...")
    logger.info(f"      Model expects {len(strategy.feature_names)} features")
    logger.info(f"      DataFrame has {len(features_latest.columns)} columns")

    # Check for missing features
    available_features = set(features_latest.columns)
    required_features = set(strategy.feature_names)
    missing_features = required_features - available_features

    if missing_features:
        logger.warning(f"      ⚠️  Missing {len(missing_features)} features:")
        logger.warning(f"      {', '.join(list(missing_features)[:10])}...")

    try:
        # Generate signals (internally uses model.predict())
        signals = strategy.generate_signals(
            df=features_latest,
            date=latest_date.to_py() if hasattr(latest_date, 'to_py') else latest_date
        )

        logger.info(f"      ✅ Generated {len(signals)} BUY signals")

        if not signals:
            logger.warning("      No signals generated (check filters and model)")
            close_database()
            return None

        # Convert signals to DataFrame for display
        predictions = []
        for signal in signals[:top_n]:
            predictions.append({
                "symbol": signal.symbol,
                "predicted_return": signal.metadata.get("predicted_return", 0),
                "rank": signal.metadata.get("rank", 0),
                "confidence": signal.confidence,
                "price": signal.metadata.get("price", 0),
                "volume": signal.metadata.get("volume", 0)
            })

        predictions_df = pl.DataFrame(predictions)

        logger.info("\n" + "=" * 80)
        logger.info(f"TOP {min(top_n, len(predictions))} STOCK PREDICTIONS")
        logger.info("=" * 80)
        print(predictions_df)
        logger.info("=" * 80)

        # Save to CSV
        output_dir = Path("/app/outputs/predictions")
        output_dir.mkdir(parents=True, exist_ok=True)

        output_file = output_dir / f"predictions_{model_name}_{latest_date.strftime('%Y%m%d') if hasattr(latest_date, 'strftime') else 'latest'}.csv"
        predictions_df.write_csv(output_file)

        logger.info(f"\n💾 Predictions saved to: {output_file}")
        logger.info(f"\n✅ Prediction generation complete!")

        close_database()
        return predictions_df

    except Exception as e:
        logger.error(f"      ❌ Prediction generation failed: {e}")
        logger.error(f"      Error details:", exc_info=True)
        close_database()
        return None


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate stock predictions using trained GBDT model"
    )
    parser.add_argument(
        "--model-name",
        default="gbdt_nifty500",
        help="MLflow model name (default: gbdt_nifty500)"
    )
    parser.add_argument(
        "--stage",
        default="Production",
        help="Model stage: Production, Staging, or version number (default: Production)"
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Prediction date in YYYY-MM-DD format (default: latest)"
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=20,
        help="Number of top stocks to return (default: 20)"
    )

    args = parser.parse_args()

    # Parse date if provided
    prediction_date = None
    if args.date:
        try:
            prediction_date = datetime.strptime(args.date, "%Y-%m-%d")
        except ValueError:
            logger.error(f"Invalid date format: {args.date}. Use YYYY-MM-DD")
            sys.exit(1)

    # Generate predictions
    result = generate_predictions(
        model_name=args.model_name,
        stage=args.stage,
        prediction_date=prediction_date,
        top_n=args.top_n
    )

    if result is None:
        logger.error("\n❌ Prediction generation failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
