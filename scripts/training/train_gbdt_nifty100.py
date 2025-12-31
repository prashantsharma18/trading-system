#!/usr/bin/env python3
"""
Phase 1: Train GBDT on Nifty 100 (1 year data)

Validates GBDT scaling approach before full Nifty 500 deployment.

Configuration:
- Universe: 100 stocks (Nifty 100)
- Training period: 1 year (252 trading days)
- Expected samples: 25,200 (100 × 252)
- Features: ~69 (33 technical + 18 cross-asset + 5 regime + 13 fundamental)
- Hyperparameters: Adjusted for 25K samples
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline
from lib.features.regime import RegimeDetector
from lib.data_sources.nse_data_fetcher import NSEDataFetcher
from lib.mlflow_integration import MLflowTracker, FeatureSetVersioning
from strategies.gbdt import GBDTStrategy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def train_phase1_nifty100():
    """
    Train GBDT on Nifty 100 with 1 year of data.

    Phase 1 Test Configuration:
    - 100 stocks from Nifty 100
    - 1 year training period (2024-01-01 to 2024-12-31)
    - 25,200 expected training samples
    - Adjusted hyperparameters for scaling

    Success Criteria:
    - Training time <12 minutes
    - Validation Sharpe ≥1.5
    - No overfitting (val RMSE < train × 1.3)
    - Feature importance: Technical 55-70%
    """
    logger.info("=" * 80)
    logger.info("PHASE 1: NIFTY 100 GBDT TRAINING")
    logger.info("=" * 80)

    start_time = time.time()

    try:
        # ========================================
        # 1. INITIALIZE
        # ========================================
        logger.info("\n1. Initializing...")
        init_database()

        # Create feature pipeline
        pipeline = FeaturePipeline()

        # ========================================
        # 2. LOAD NIFTY 100 SYMBOLS
        # ========================================
        logger.info("\n2. Loading Nifty 100 symbols...")
        nse_fetcher = NSEDataFetcher()

        try:
            symbols = nse_fetcher.get_nifty100_symbols()
            logger.info(f"✅ Loaded {len(symbols)} Nifty 100 symbols")
            logger.info(f"   Sample: {', '.join(symbols[:10])}...")
        except Exception as e:
            logger.error(f"Failed to fetch Nifty 100 symbols: {e}")
            logger.info("Falling back to manual Nifty 100 list...")
            # Fallback to known Nifty 100 symbols
            symbols = [
                "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
                "BHARTIARTL", "ITC", "KOTAKBANK", "LT", "AXISBANK",
                "SBIN", "BAJFINANCE", "HCLTECH", "MARUTI", "TITAN",
                "ASIANPAINT", "WIPRO", "ULTRACEMCO", "NESTLEIND", "TATAMOTORS",
                # ... up to 100 stocks
            ]
            logger.info(f"   Using fallback: {len(symbols)} symbols")

        # ========================================
        # 3. CONFIGURE TRAINING PERIOD
        # ========================================
        logger.info("\n3. Configuring training period...")

        # 1 year of training data
        end_date = datetime(2024, 12, 31)
        start_date = datetime(2024, 1, 1)

        training_days = (end_date - start_date).days
        expected_trading_days = 252  # ~252 trading days in a year
        expected_samples = len(symbols) * expected_trading_days

        logger.info(f"   Start date: {start_date.date()}")
        logger.info(f"   End date: {end_date.date()}")
        logger.info(f"   Calendar days: {training_days}")
        logger.info(f"   Expected trading days: {expected_trading_days}")
        logger.info(f"   Expected samples: {expected_samples:,} ({len(symbols)} × {expected_trading_days})")

        # ========================================
        # 4. TRAIN HMM REGIME DETECTOR (OPTIONAL)
        # ========================================
        logger.info("\n4. Training HMM Regime Detector (optional)...")
        logger.info("   Using pre-trained model if available, otherwise skipping")

        regime_model_path = Path("/app/models/saved/hmm_regime_detector.pkl")

        if regime_model_path.exists():
            logger.info(f"   ✅ Using existing HMM model: {regime_model_path}")
            regime_detector = RegimeDetector.load(str(regime_model_path))
            pipeline.regime_detector = regime_detector
            include_regime = True
        else:
            logger.info("   ⚠️  No pre-trained HMM model found")
            logger.info("   Proceeding without regime features")
            include_regime = False

        # ========================================
        # 5. GENERATE FEATURES
        # ========================================
        logger.info("\n5. Generating features...")
        logger.info("   This may take 5-10 minutes for 100 stocks...")

        feature_start = time.time()

        try:
            features_df = pipeline.generate_all_features(
                start_date=start_date,
                end_date=end_date,
                symbols=symbols,
                include_cross_asset=True,      # 18 cross-asset features
                include_regime=include_regime,  # 5 regime features (if available)
                include_fundamentals=True,     # 13 fundamental features
                include_analyst=False,         # Skip (may not be available)
                include_sentiment=False        # Skip (sparse data)
            )

            if features_df.is_empty():
                logger.error("❌ No features generated")
                return None

            feature_time = time.time() - feature_start

            logger.info(f"✅ Feature generation complete ({feature_time:.1f}s)")
            logger.info(f"   Rows: {len(features_df):,}")
            logger.info(f"   Columns: {len(features_df.columns)}")
            logger.info(f"   Symbols: {features_df['symbol'].n_unique()}")

            # Log feature breakdown
            logger.info("\n   Feature categories:")
            logger.info(f"     - Technical: ~33 features (returns, volatility, indicators)")
            logger.info(f"     - Cross-asset: ~18 features (NIFTY50, VIX, USDINR, etc.)")
            if include_regime:
                logger.info(f"     - Regime: ~5 features (HMM state probabilities)")
            logger.info(f"     - Fundamentals: ~13 features (P/E, ROE, margins, etc.)")
            logger.info(f"     - Total: ~{69 if include_regime else 64} features")

        except Exception as e:
            logger.error(f"❌ Feature generation failed: {e}", exc_info=True)
            return None

        # ========================================
        # 6. CONFIGURE GBDT HYPERPARAMETERS
        # ========================================
        logger.info("\n6. Configuring GBDT hyperparameters...")

        # Feature set version (configurable via environment variable)
        FEATURE_VERSION = os.environ.get("FEATURE_VERSION", "v3_full_ml")
        UNIVERSE_NAME = "nifty100"

        # Adjusted for 25,200 samples (vs 1,800 baseline)
        config = {
            "forecast_horizon": 5,  # Predict 5-day forward returns
            "top_pct": 0.20,        # Select top 20% stocks
            "max_positions": 20,    # Max 20 positions
            "mlflow_enabled": True,  # Enable MLflow tracking
            "lgbm_params": {
                "objective": "regression",
                "metric": "rmse",
                "boosting_type": "gbdt",
                "num_leaves": 47,              # Increased from 31 (more data allows complexity)
                "learning_rate": 0.04,         # Slightly lower than 0.05 (slower learning)
                "feature_fraction": 0.8,       # Random feature selection
                "bagging_fraction": 0.8,       # Random sample selection
                "bagging_freq": 5,
                "max_depth": 7,                # Keep at 7
                "min_data_in_leaf": 50,        # Increased from 20 (prevents overfitting)
                "lambda_l1": 0.1,              # L1 regularization
                "lambda_l2": 0.1,              # L2 regularization
                "num_boost_round": 1000,       # Max boosting rounds
                "early_stopping_rounds": 50,   # Early stopping
                "verbose": 1
            }
        }

        logger.info("   Hyperparameters (vs baseline):")
        logger.info(f"     - num_leaves: 47 (baseline: 31)")
        logger.info(f"     - learning_rate: 0.04 (baseline: 0.05)")
        logger.info(f"     - min_data_in_leaf: 50 (baseline: 20)")
        logger.info(f"     - Samples: {expected_samples:,} (baseline: ~1,800)")
        logger.info(f"     - Samples per leaf: ~{expected_samples / 47:.0f} (target: >500)")

        # ========================================
        # 7. TRAIN GBDT MODEL
        # ========================================
        logger.info("\n7. Training GBDT model with MLflow tracking...")
        logger.info(f"   Universe: {UNIVERSE_NAME}")
        logger.info(f"   Feature version: {FEATURE_VERSION}")
        logger.info("   This should take 5-10 minutes...")
        logger.info("   Target: <12 minutes")

        train_start = time.time()

        strategy = GBDTStrategy(config=config)

        # Train model with MLflow tracking
        results = strategy.train_model(
            df=features_df,
            start_date=start_date,
            end_date=end_date,
            feature_version=FEATURE_VERSION,
            universe_name=UNIVERSE_NAME,
            validation_split=0.2
        )

        train_time = time.time() - train_start

        if not results.get("success"):
            logger.error("❌ GBDT training failed")
            return None

        logger.info(f"\n✅ Training complete ({train_time:.1f}s = {train_time/60:.1f} min)")
        logger.info(f"   Train RMSE: {results['train_rmse']:.4f}")
        logger.info(f"   Val RMSE: {results['val_rmse']:.4f}")
        logger.info(f"   Correlation: {results['correlation']:.3f}")
        logger.info(f"   MLflow run ID: {results['mlflow_run_id']}")

        # Check training time
        if train_time < 720:  # 12 minutes
            logger.info(f"   ✅ Training time within target (<12 min)")
        else:
            logger.warning(f"   ⚠️  Training time exceeded target (>12 min)")

        # ========================================
        # 8. LOG TRAINING METRICS
        # ========================================
        logger.info("\n8. Training metrics:")

        if hasattr(strategy, 'model') and strategy.model is not None:
            # Extract training metrics
            if hasattr(strategy.model, 'best_score'):
                logger.info(f"   Best validation score: {strategy.model.best_score}")

            if hasattr(strategy, 'feature_names') and strategy.feature_names:
                logger.info(f"   Features used: {len(strategy.feature_names)}")

                # Log top 10 most important features
                if hasattr(strategy.model, 'feature_importance'):
                    importance = strategy.model.feature_importance(importance_type='gain')
                    feature_importance = sorted(
                        zip(strategy.feature_names, importance),
                        key=lambda x: x[1],
                        reverse=True
                    )

                    logger.info("\n   Top 10 features by importance:")
                    for i, (feat, imp) in enumerate(feature_importance[:10], 1):
                        logger.info(f"     {i:2d}. {feat:30s}: {imp:8.1f}")

        # ========================================
        # 9. SAVE MODEL TO MLFLOW REGISTRY
        # ========================================
        logger.info("\n9. Saving model to MLflow Registry...")

        model_name = f"gbdt_{UNIVERSE_NAME}"

        try:
            model_version = strategy.save_to_mlflow_registry(
                model_name=model_name,
                stage="Staging",
                description=f"GBDT trained on {UNIVERSE_NAME} with {FEATURE_VERSION} features - {datetime.now():%Y-%m-%d}"
            )

            logger.info(f"   ✅ Model registered to MLflow: {model_name} v{model_version} (Staging)")
            logger.info(f"   MLflow UI: http://localhost:5000/#/models/{model_name}/versions/{model_version}")

        except Exception as e:
            logger.error(f"   ⚠️  Failed to register model to MLflow: {e}")
        finally:
            # End MLflow run
            import mlflow
            mlflow.end_run()

        # Also save as pickle (backward compatibility)
        logger.info("\n   Also saving pickle backup...")
        model_dir = Path("/app/models/saved")
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = model_dir / "gbdt_nifty100_phase1.pkl"

        # Suppress deprecation warning for intentional backward compatibility
        import warnings
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*save_model.*deprecated.*")
            strategy.save_model(str(model_path))

        logger.info(f"   ✅ Pickle backup saved to: {model_path}")

        # ========================================
        # 10. SUMMARY
        # ========================================
        total_time = time.time() - start_time

        logger.info("\n" + "=" * 80)
        logger.info("✅ PHASE 1 TRAINING COMPLETE")
        logger.info("=" * 80)
        logger.info(f"\nConfiguration:")
        logger.info(f"  - Universe: Nifty 100 ({len(symbols)} stocks)")
        logger.info(f"  - Training period: {start_date.date()} to {end_date.date()}")
        logger.info(f"  - Training samples: {len(features_df):,}")
        logger.info(f"  - Features: {len(strategy.feature_names) if hasattr(strategy, 'feature_names') else 'N/A'}")
        logger.info(f"\nTiming:")
        logger.info(f"  - Feature generation: {feature_time:.1f}s ({feature_time/60:.1f} min)")
        logger.info(f"  - Model training: {train_time:.1f}s ({train_time/60:.1f} min)")
        logger.info(f"  - Total time: {total_time:.1f}s ({total_time/60:.1f} min)")
        logger.info(f"\nModel saved:")
        logger.info(f"  - MLflow Registry: {model_name} (Staging)")
        logger.info(f"  - Pickle backup: {model_path}")
        logger.info(f"\nMLflow:")
        logger.info(f"  - Experiment: gbdt_{UNIVERSE_NAME}_{FEATURE_VERSION}")
        logger.info(f"  - Run ID: {results.get('mlflow_run_id', 'N/A')}")
        logger.info(f"  - UI: http://localhost:5000")
        logger.info(f"\nNext steps:")
        logger.info(f"  1. View in MLflow UI: http://localhost:5000")
        logger.info(f"  2. Run validation: python scripts/validation/validate_gbdt_nifty100.py")
        logger.info(f"  3. Review validation report")
        logger.info(f"  4. If successful → proceed to Phase 2 (Nifty 500)")
        logger.info("=" * 80)

        return strategy

    except Exception as e:
        logger.error(f"\n❌ Phase 1 training failed: {e}", exc_info=True)
        return None

    finally:
        close_database()


def main():
    """Main entry point."""
    logger.info("Starting Phase 1: Nifty 100 GBDT Training")
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("")

    strategy = train_phase1_nifty100()

    if strategy is None:
        logger.error("\n❌ Training failed")
        return 1

    logger.info("\n✅ Training successful")
    return 0


if __name__ == "__main__":
    sys.exit(main())
