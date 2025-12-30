#!/usr/bin/env python3
"""
Phase 2: Train GBDT on Nifty 500 (Top 250 Liquid Stocks)

Production-scale GBDT training with comprehensive liquidity filtering.

Configuration:
- Universe: 250 liquid stocks from Nifty 500
- Training period: 1 year (252 trading days) - 2024 data
- Expected samples: 63,000 (250 × 252)
- Features: ~93 (technical + cross-asset + fundamentals)
- Hyperparameters: Adjusted for 63K samples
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
from lib.config.liquidity_filter import LiquidityFilter
from lib.mlflow_integration import MLflowTracker, FeatureSetVersioning
from strategies.gbdt import GBDTStrategy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def train_phase2_nifty500():
    """
    Train GBDT on top 250 liquid stocks from Nifty 500.

    Phase 2 Production Configuration:
    - 250 liquid stocks from Nifty 500 (filtered by dollar volume)
    - 1 year training period (2024-01-01 to 2024-12-31)
    - 63,000 expected training samples (250 × 252)
    - Hyperparameters adjusted for 63K samples

    Success Criteria:
    - Training time <15 minutes
    - Validation Sharpe ≥1.5
    - IC ≥0.05
    - No overfitting (val RMSE < train × 1.3)
    - Feature importance: Technical 55-75%
    """
    logger.info("=" * 80)
    logger.info("PHASE 2: NIFTY 500 GBDT TRAINING (Top 250 Liquid)")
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
        # 2. SELECT TOP 250 LIQUID STOCKS FROM NIFTY 500
        # ========================================
        logger.info("\n2. Selecting top 250 liquid stocks from Nifty 500...")

        liquidity_filter = LiquidityFilter(lookback_days=60)

        try:
            symbols = liquidity_filter.get_liquid_stocks(
                index_name='NIFTY 500',
                top_n=250,
                min_volume=100_000,
                min_market_cap=1000  # ₹1,000 crore minimum
            )
            logger.info(f"✅ Selected {len(symbols)} liquid stocks from Nifty 500")
            logger.info(f"   Top 10: {', '.join(symbols[:10])}...")
        except Exception as e:
            logger.error(f"Failed to fetch liquid stocks: {e}")
            raise RuntimeError("Liquidity filter failed - cannot proceed")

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
        logger.info("   This may take 10-15 minutes for 250 stocks...")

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
            logger.info(f"     - Total: ~{98 if include_regime else 93} features")

        except Exception as e:
            logger.error(f"❌ Feature generation failed: {e}", exc_info=True)
            return None

        # ========================================
        # 6. CONFIGURE GBDT HYPERPARAMETERS
        # ========================================
        logger.info("\n6. Configuring GBDT hyperparameters...")

        # Feature set version (configurable via environment variable)
        FEATURE_VERSION = os.environ.get("FEATURE_VERSION", "v3_full_ml")
        UNIVERSE_NAME = "nifty500"

        # Adjusted for 63,000 samples (250 stocks × 252 days)
        config = {
            "forecast_horizon": 5,  # Predict 5-day forward returns
            "top_pct": 0.20,        # Select top 20% stocks
            "max_positions": 20,    # Max 20 positions
            "mlflow_enabled": True,  # Enable MLflow tracking
            "lgbm_params": {
                "objective": "regression",
                "metric": "rmse",
                "boosting_type": "gbdt",
                "num_leaves": 55,              # Adjusted for 63K samples (between 47 and 63)
                "learning_rate": 0.03,         # Lower for larger dataset
                "feature_fraction": 0.8,       # Random feature selection
                "bagging_fraction": 0.8,       # Random sample selection
                "bagging_freq": 5,
                "max_depth": 8,                # Increased from 7
                "min_data_in_leaf": 80,        # Adjusted for 63K (between 50 and 100)
                "lambda_l1": 0.1,              # L1 regularization
                "lambda_l2": 0.1,              # L2 regularization
                "num_boost_round": 750,        # Reduced from 1000
                "early_stopping_rounds": 40,   # Reduced from 50
                "verbose": 1
            }
        }

        logger.info("   Hyperparameters (Phase 2 for 63K samples):")
        logger.info(f"     - num_leaves: 55 (vs Phase 1: 47)")
        logger.info(f"     - learning_rate: 0.03 (vs Phase 1: 0.04)")
        logger.info(f"     - min_data_in_leaf: 80 (vs Phase 1: 50)")
        logger.info(f"     - max_depth: 8 (vs Phase 1: 7)")
        logger.info(f"     - Samples: {expected_samples:,} (Phase 1: ~25,200)")
        logger.info(f"     - Samples per leaf: ~{expected_samples / 55:.0f} (target: >1000)")

        # ========================================
        # 7. TRAIN GBDT MODEL
        # ========================================
        logger.info("\n7. Training GBDT model with MLflow tracking...")
        logger.info(f"   Universe: {UNIVERSE_NAME}")
        logger.info(f"   Feature version: {FEATURE_VERSION}")
        logger.info("   This should take 3-8 minutes...")
        logger.info("   Target: <15 minutes")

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
        if train_time < 900:  # 15 minutes
            logger.info(f"   ✅ Training time within target (<15 min)")
        else:
            logger.warning(f"   ⚠️  Training time exceeded target (>15 min)")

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
        model_path = model_dir / "gbdt_nifty500_phase2.pkl"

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
        logger.info("✅ PHASE 2 TRAINING COMPLETE")
        logger.info("=" * 80)
        logger.info(f"\nConfiguration:")
        logger.info(f"  - Universe: Nifty 500 Top 250 Liquid ({len(symbols)} stocks)")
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
        logger.info(f"  2. Run validation: python scripts/validation/validate_gbdt_nifty500.py")
        logger.info(f"  3. Review comprehensive validation report")
        logger.info(f"  4. If successful → deploy to production (promote Staging → Production)")
        logger.info("=" * 80)

        return strategy

    except Exception as e:
        logger.error(f"\n❌ Phase 2 training failed: {e}", exc_info=True)
        return None

    finally:
        close_database()


def main():
    """Main entry point."""
    logger.info("Starting Phase 2: Nifty 500 GBDT Training (Top 250 Liquid)")
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("")

    strategy = train_phase2_nifty500()

    if strategy is None:
        logger.error("\n❌ Training failed")
        return 1

    logger.info("\n✅ Training successful")
    return 0


if __name__ == "__main__":
    sys.exit(main())
