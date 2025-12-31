"""
Gradient Boosted Decision Tree (GBDT) Forecaster Strategy.

This is the core ML engine for alpha generation. Uses LightGBM to forecast
future returns based on technical indicators, cross-asset signals, and regime features.

Strategy Logic:
1. Train GBDT model on historical features to predict forward returns
2. Generate predictions for all stocks
3. Rank stocks by predicted return
4. Long top predicted performers
5. Retrain model periodically (monthly)

Expected Performance:
- Sharpe: 1.5-2.0 (best performing V1 strategy)
- Max DD: -12%
- Win Rate: 50-55%
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import pickle
from pathlib import Path

import polars as pl
import numpy as np
import lightgbm as lgb
from sklearn.model_selection import train_test_split
import mlflow
from mlflow.tracking import MlflowClient

from strategies.base import BaseStrategy, Signal
from lib.mlflow_integration import MLflowTracker, FeatureSetVersioning

logger = logging.getLogger(__name__)


class GBDTStrategy(BaseStrategy):
    """
    Gradient Boosted Decision Tree forecaster.

    Predicts forward returns using technical indicators, cross-asset signals,
    and regime features. This is the core ML engine for alpha generation.
    """

    def __init__(self, config: Optional[dict] = None):
        """
        Initialize GBDT strategy.

        Config parameters:
            forecast_horizon: Days ahead to forecast (default: 5 = 1 week)
            top_pct: Percentage of top stocks to buy (default: 0.20 = top 20%)
            max_positions: Maximum number of positions (default: 20)
            min_price: Minimum stock price (default: 50)
            min_volume: Minimum daily volume (default: 1M)
            rebalance_days: Days between rebalances (default: 5 = weekly)
            retrain_days: Days between model retraining (default: 21 = monthly)
            lgbm_params: LightGBM hyperparameters (optional)
        """
        default_config = {
            "forecast_horizon": 5,  # Predict 5-day forward return
            "top_pct": 0.20,  # Top 20%
            "max_positions": 20,
            "min_price": 50.0,
            "min_volume": 1_000_000.0,
            "rebalance_days": 5,  # Weekly rebalance
            "retrain_days": 21,  # Monthly retrain
            "lgbm_params": {
                "objective": "regression",
                "metric": "rmse",
                "boosting_type": "gbdt",
                "num_leaves": 31,
                "learning_rate": 0.05,
                "feature_fraction": 0.8,
                "bagging_fraction": 0.8,
                "bagging_freq": 5,
                "max_depth": 7,
                "min_data_in_leaf": 20,
                "lambda_l1": 0.1,
                "lambda_l2": 0.1,
                "verbose": -1
            }
        }

        # Merge with provided config
        if config:
            default_config.update(config)
            # Merge lgbm_params separately
            if "lgbm_params" in config:
                default_config["lgbm_params"].update(config["lgbm_params"])

        super().__init__(name="gbdt_forecaster", config=default_config)

        # Model state
        self.model: Optional[lgb.Booster] = None
        self.last_train_date: Optional[datetime] = None
        self.feature_names: List[str] = []
        self.feature_importance: Optional[Dict[str, float]] = None

        # MLflow integration
        self.mlflow_tracker = MLflowTracker()
        self.mlflow_run_id: Optional[str] = None
        self.mlflow_enabled = config.get("mlflow_enabled", True) if config else True

    def get_required_features(self) -> List[str]:
        """
        Required features for GBDT strategy.

        Returns all technical, cross-asset, and regime features.

        Returns:
            List of required feature names
        """
        # Technical features (adjusted for 6 months of data)
        technical = [
            "return_1d", "return_5d", "return_20d", "return_60d",
            "volatility_20d", "volatility_60d",
            "sma_20", "sma_50",
            "price_to_sma_20", "price_to_sma_50",
            "bb_width", "bb_position",
            "rsi_14",
            "macd", "macd_signal", "macd_histogram",
            "atr_14", "atr_14_pct",
            "adx_14",
            "volume_ratio_20d", "volume_ratio_60d",
            "dollar_volume", "obv",
            "dist_from_high_120d", "dist_from_low_120d",
            "high_120d", "low_120d",
            "bb_middle", "bb_upper", "bb_lower",
            "volume_ma_20", "volume_ma_60"
        ]

        # Cross-asset features (if available)
        cross_asset = [
            "currency_momentum",
            "risk_off_indicator",
            "energy_momentum",
            "global_sentiment",
            "market_momentum",
            "volatility_level",
            "volatility_trend"
        ]

        # Regime features (if available)
        regime = [
            "regime_0_prob", "regime_1_prob", "regime_2_prob", "regime_3_prob",
            "regime_most_likely"
        ]

        # Basic OHLCV
        basic = ["time", "symbol", "close", "volume"]

        # Combine all (cross_asset and regime are optional)
        return basic + technical  # Start with just technical features

    def prepare_training_data(self, df: pl.DataFrame, forecast_horizon: int = 5) -> tuple:
        """
        Prepare training data with forward returns as target.

        Args:
            df: DataFrame with features for all stocks
            forecast_horizon: Days ahead to forecast

        Returns:
            Tuple of (X, y, feature_names) where:
                X: Feature matrix (numpy array)
                y: Target variable (forward returns)
                feature_names: List of feature column names
        """
        logger.info(f"Preparing training data with {forecast_horizon}-day forecast horizon")

        # Sort by symbol and time
        df = df.sort(["symbol", "time"])

        # Calculate forward return (target variable)
        # Group by symbol and shift future close price
        df = df.with_columns([
            (pl.col("close").shift(-forecast_horizon).over("symbol") / pl.col("close") - 1.0)
            .alias("forward_return")
        ])

        # Remove rows with null forward return (last N rows per stock)
        df = df.filter(pl.col("forward_return").is_not_null())

        # Get feature columns (exclude metadata and target)
        exclude_cols = {"time", "symbol", "forward_return"}
        feature_cols = [col for col in df.columns if col not in exclude_cols]

        # Filter to only features that exist
        available_features = [col for col in feature_cols if col in df.columns]

        logger.info(f"Using {len(available_features)} features for training")

        # Fill nulls instead of dropping rows
        # This is important because fundamentals/sentiment aren't available for all stocks/dates
        df_clean = df.select(available_features + ["forward_return"])

        # Fill nulls with 0 for most features (safer than dropping data)
        # Technical indicators should not have nulls, but fundamentals/sentiment might
        for col in available_features:
            if df_clean[col].null_count() > 0:
                df_clean = df_clean.with_columns(pl.col(col).fill_null(0))

        # Cast all features to float64 to ensure consistency
        # Filter out non-scalar columns (like lists from regime features)
        clean_features = []
        for col in available_features:
            col_dtype = df_clean[col].dtype
            # Check if it's a list type
            if isinstance(col_dtype, pl.List):
                logger.warning(f"Skipping list column: {col}")
                continue
            # Try to cast to float64
            try:
                if col_dtype != pl.Float64:
                    df_clean = df_clean.with_columns(pl.col(col).cast(pl.Float64))
                clean_features.append(col)
            except Exception as e:
                logger.warning(f"Could not cast {col} to Float64: {e}")

        # Update available_features to only include clean features
        available_features = clean_features
        logger.info(f"Using {len(available_features)} features after type filtering")

        # Still drop rows where forward_return is null (target variable)
        df_clean = df_clean.filter(pl.col("forward_return").is_not_null())

        if df_clean.is_empty():
            logger.error("No clean training data after removing nulls")
            return None, None, []

        # Extract features and target - now all guaranteed to be float64
        X = df_clean.select(available_features).to_numpy(writable=True)
        y = df_clean["forward_return"].to_numpy(writable=True)

        logger.info(f"Training data shape: X={X.shape}, y={y.shape}")
        null_counts = sum(1 for col in available_features if df.select(col).null_count().item() > 0)
        if null_counts > 0:
            logger.info(f"Filled nulls in {null_counts} feature columns with 0")

        return X, y, available_features

    def train_model(
        self,
        df: pl.DataFrame,
        start_date: datetime = None,
        end_date: datetime = None,
        feature_version: str = "v3_full_ml",
        universe_name: str = "nifty500",
        validation_split: float = 0.2
    ) -> Dict[str, Any]:
        """
        Train GBDT model with MLflow tracking.

        Args:
            df: DataFrame with features and historical data
            start_date: Training start date (for logging)
            end_date: Training end date (for logging)
            feature_version: Feature set version (v1_baseline, v2_with_regime, v3_full_ml, etc.)
            universe_name: Stock universe identifier (nifty100, nifty500, etc.)
            validation_split: Fraction of data for validation

        Returns:
            Dict with training metrics and MLflow run_id
        """
        training_start_time = datetime.now()

        logger.info("=" * 60)
        logger.info("Training GBDT model")
        logger.info("=" * 60)

        # Validate feature set
        if self.mlflow_enabled:
            try:
                feature_config = FeatureSetVersioning.get_feature_config(feature_version)
                logger.info(f"Using feature set: {feature_version} - {feature_config['description']}")
            except ValueError as e:
                logger.warning(f"Invalid feature version: {e}, continuing anyway")

            # START MLFLOW RUN
            self.mlflow_run_id = self.mlflow_tracker.start_training_run(
                strategy_name="gbdt",
                universe=universe_name,
                feature_version=feature_version,
                params={
                    **self.config["lgbm_params"],
                    "forecast_horizon": self.config["forecast_horizon"],
                    "top_pct": self.config["top_pct"],
                    "max_positions": self.config["max_positions"],
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None,
                    "validation_split": validation_split
                }
            )

        # Prepare training data
        forecast_horizon = self.get_config("forecast_horizon", 5)
        X, y, feature_names = self.prepare_training_data(df, forecast_horizon)

        if X is None or len(X) == 0:
            logger.error("Failed to prepare training data")
            return {"success": False, "error": "Failed to prepare training data"}

        self.feature_names = feature_names

        # Split into train/validation
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=42, shuffle=False
        )

        logger.info(f"Train size: {len(X_train)}, Validation size: {len(X_val)}")

        # Create LightGBM datasets
        train_data = lgb.Dataset(X_train, label=y_train, feature_name=feature_names)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data, feature_name=feature_names)

        # Get LightGBM parameters
        params = self.get_config("lgbm_params", {})

        # Train model
        logger.info("Training LightGBM model...")

        callbacks = [
            lgb.log_evaluation(period=50),
            lgb.early_stopping(stopping_rounds=50, verbose=True)
        ]

        self.model = lgb.train(
            params,
            train_data,
            num_boost_round=1000,
            valid_sets=[train_data, val_data],
            valid_names=["train", "valid"],
            callbacks=callbacks
        )

        # Calculate feature importance
        importance = self.model.feature_importance(importance_type='gain')
        self.feature_importance = {
            name: float(imp) for name, imp in zip(feature_names, importance)
        }

        # Sort by importance
        sorted_importance = sorted(
            self.feature_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )

        logger.info("\nTop 10 Most Important Features:")
        for i, (feature, importance) in enumerate(sorted_importance[:10], 1):
            logger.info(f"  {i}. {feature}: {importance:.2f}")

        # Calculate metrics
        train_pred = self.model.predict(X_train)
        val_pred = self.model.predict(X_val)

        train_rmse = np.sqrt(np.mean((train_pred - y_train) ** 2))
        val_rmse = np.sqrt(np.mean((val_pred - y_val) ** 2))
        train_mae = np.mean(np.abs(train_pred - y_train))
        val_mae = np.mean(np.abs(val_pred - y_val))
        correlation = np.corrcoef(val_pred, y_val)[0, 1]

        training_time_sec = (datetime.now() - training_start_time).total_seconds()

        logger.info("\nValidation Metrics:")
        logger.info(f"  Train RMSE: {train_rmse:.4f}")
        logger.info(f"  Val RMSE: {val_rmse:.4f}")
        logger.info(f"  Train MAE: {train_mae:.4f}")
        logger.info(f"  Val MAE: {val_mae:.4f}")
        logger.info(f"  Correlation: {correlation:.4f}")
        logger.info(f"  Training time: {training_time_sec:.1f}s")

        # LOG TO MLFLOW
        if self.mlflow_enabled and self.mlflow_run_id:
            self.mlflow_tracker.log_training_metrics(
                train_rmse=train_rmse,
                val_rmse=val_rmse,
                train_mae=train_mae,
                val_mae=val_mae,
                correlation=correlation,
                training_time_sec=training_time_sec,
                num_samples=len(X_train) + len(X_val),
                num_features=len(self.feature_names)
            )

            self.mlflow_tracker.log_feature_importance(self.feature_importance)

            try:
                FeatureSetVersioning.log_feature_set_to_mlflow(feature_version)
            except ValueError:
                pass  # Feature version not in predefined sets, skip

        # Update state
        self.last_train_date = end_date if end_date else datetime.now()

        logger.info("=" * 60)
        logger.info("✅ Model training complete!")
        logger.info("=" * 60)

        # Return results dictionary
        results = {
            "success": True,
            "train_rmse": train_rmse,
            "val_rmse": val_rmse,
            "train_mae": train_mae,
            "val_mae": val_mae,
            "correlation": correlation,
            "training_time_sec": training_time_sec,
            "num_samples": len(X_train) + len(X_val),
            "num_features": len(self.feature_names),
            "mlflow_run_id": self.mlflow_run_id
        }

        return results

    def should_retrain(self, date: datetime) -> bool:
        """
        Check if model should be retrained.

        Args:
            date: Current date

        Returns:
            True if should retrain
        """
        if self.model is None or self.last_train_date is None:
            return True

        # Handle timezone-aware and timezone-naive datetime comparison
        date_naive = date.replace(tzinfo=None) if date.tzinfo else date
        last_train_naive = self.last_train_date.replace(tzinfo=None) if self.last_train_date.tzinfo else self.last_train_date

        days_since_train = (date_naive - last_train_naive).days
        retrain_days = self.get_config("retrain_days", 21)

        return days_since_train >= retrain_days

    def should_rebalance(self, date: datetime) -> bool:
        """
        Check if portfolio should be rebalanced.

        Args:
            date: Current date

        Returns:
            True if should rebalance
        """
        # Always rebalance if no positions yet
        # In backtesting, we'll track last rebalance in the backtest engine
        # For now, just use rebalance_days
        rebalance_days = self.get_config("rebalance_days", 5)
        return True  # Let backtest engine handle this

    def generate_signals(self, df: pl.DataFrame, date: datetime) -> List[Signal]:
        """
        Generate trading signals using GBDT predictions.

        Args:
            df: DataFrame with features for all stocks
            date: Date to generate signals for

        Returns:
            List of Signal objects
        """
        logger.info(f"Generating GBDT signals for {date}")

        # Check if model needs retraining
        if self.should_retrain(date):
            logger.info("Model needs retraining")
            # Note: In backtesting, we train once at the beginning
            # In production, we'd retrain here using historical data up to 'date'
            if self.model is None:
                logger.error("No model available and cannot retrain during signal generation")
                return []

        # Validate features
        if not self.validate_features(df):
            logger.error("Missing required features")
            return []

        # Filter universe (liquidity, price)
        min_price = self.get_config("min_price", 50.0)
        min_volume = self.get_config("min_volume", 1_000_000.0)

        df_filtered = self.filter_universe(
            df, date,
            min_price=min_price,
            min_volume=min_volume
        )

        if df_filtered.is_empty():
            logger.warning(f"No stocks pass filters on {date}")
            return []

        # Prepare features for prediction
        # Get only the features used in training
        try:
            df_features = df_filtered.select(["symbol"] + self.feature_names)
        except Exception as e:
            logger.error(f"Error selecting features: {e}")
            logger.error(f"Required features: {self.feature_names}")
            logger.error(f"Available features: {df_filtered.columns}")
            return []

        # Fill nulls instead of dropping (same as training)
        df_clean = df_features
        for col in self.feature_names:
            if col in df_clean.columns and df_clean[col].null_count() > 0:
                df_clean = df_clean.with_columns(pl.col(col).fill_null(0))

        # Cast all features to float64 to ensure consistency (same as training)
        # Skip list columns (same filtering as training)
        for col in self.feature_names:
            if col in df_clean.columns:
                col_dtype = df_clean[col].dtype
                # Skip list types
                if isinstance(col_dtype, pl.List):
                    continue
                # Cast to float64
                try:
                    if col_dtype != pl.Float64:
                        df_clean = df_clean.with_columns(pl.col(col).cast(pl.Float64))
                except Exception:
                    pass  # Skip problematic columns

        if df_clean.is_empty():
            logger.warning(f"No stocks with features on {date}")
            return []

        # Update df_filtered to match cleaned features
        clean_symbols = df_clean["symbol"].to_list()
        df_filtered = df_filtered.filter(pl.col("symbol").is_in(clean_symbols))

        # Get feature matrix (exclude symbol column) - now all float64
        X = df_clean.select(self.feature_names).to_numpy()

        # Generate predictions
        predictions = self.model.predict(X)

        # Add predictions to dataframe
        df_filtered = df_filtered.with_columns([
            pl.Series("predicted_return", predictions.tolist())
        ])

        # Rank by predicted return
        df_ranked = self.rank_stocks(df_filtered, "predicted_return", ascending=False)

        # Determine number of stocks to buy (top X%)
        total_stocks = len(df_ranked)
        top_pct = self.get_config("top_pct", 0.20)
        max_positions = self.get_config("max_positions", 20)

        n_to_buy = min(int(total_stocks * top_pct), max_positions)

        if n_to_buy == 0:
            logger.warning(f"No stocks to buy (universe too small)")
            return []

        # Select top N stocks
        df_top = df_ranked.head(n_to_buy)

        logger.info(f"Selected {n_to_buy} stocks out of {total_stocks}")
        logger.info(f"Predicted return range: {predictions.min():.2%} to {predictions.max():.2%}")

        # Generate BUY signals
        signals = []

        for row in df_top.iter_rows(named=True):
            # Calculate confidence based on predicted return
            # Normalize to 0-1 range using sigmoid-like function
            pred_return = float(row["predicted_return"])
            confidence = float(1.0 / (1.0 + np.exp(-10 * pred_return)))  # Sigmoid scaling

            signal = Signal(
                symbol=row["symbol"],
                date=date,
                signal_type='BUY',
                confidence=confidence,
                metadata={
                    "predicted_return": pred_return,
                    "rank": row["rank"],
                    "price": row["close"],
                    "volume": row["volume"]
                }
            )

            signals.append(signal)

        # Calculate equal weights
        signals = self.calculate_portfolio_weights(signals, weighting_scheme="equal")

        logger.info(f"Generated {len(signals)} BUY signals")

        return signals

    def save_to_mlflow_registry(
        self,
        model_name: str,
        stage: str = "Staging",
        description: Optional[str] = None
    ) -> str:
        """
        Save model to MLflow Model Registry.

        Args:
            model_name: Registry name (e.g., "gbdt_nifty500")
            stage: Initial stage - "Staging", "Production", or "None" (default: "Staging")
            description: Optional model description

        Returns:
            model_version (e.g., "3")
        """
        if not self.mlflow_enabled or self.mlflow_run_id is None:
            raise ValueError("MLflow tracking not enabled or no active run")

        if self.model is None:
            raise ValueError("No trained model to register")

        # Check if run is already active
        active_run = mlflow.active_run()

        if active_run and active_run.info.run_id == self.mlflow_run_id:
            # Run is already active, use it directly
            version = self.mlflow_tracker.register_model(
                model=self.model,
                model_name=model_name,
                stage=stage,
                description=description
            )
        else:
            # Need to resume the run
            with mlflow.start_run(run_id=self.mlflow_run_id):
                version = self.mlflow_tracker.register_model(
                    model=self.model,
                    model_name=model_name,
                    stage=stage,
                    description=description
                )

        logger.info(f"✅ Model registered: {model_name} v{version} ({stage})")
        return version

    @classmethod
    def load_from_mlflow_registry(
        cls,
        model_name: str,
        stage: str = "Production",
        config: Optional[dict] = None
    ) -> "GBDTStrategy":
        """
        Load model from MLflow Model Registry.

        Args:
            model_name: Model registry name (e.g., "gbdt_nifty500")
            stage: "Production", "Staging", or version number (e.g., "1", "2", "3")
            config: Optional strategy config

        Returns:
            GBDTStrategy instance with loaded model
        """
        strategy = cls(config=config)

        # Load metadata from MLflow run
        client = MlflowClient()

        try:
            # MLflow 2.9+ uses aliases (lowercase) instead of stages
            # Try alias-based loading first (new API)
            if stage in ["Production", "Staging"]:
                alias = stage.lower()  # "production" or "staging"

                try:
                    # Try loading by alias (MLflow 2.9+)
                    model_uri = f"models:/{model_name}@{alias}"
                    strategy.model = mlflow.lightgbm.load_model(model_uri)

                    # Get model version from alias
                    model_version = client.get_model_version_by_alias(model_name, alias)
                    version = model_version

                    logger.info(f"Loaded model using alias '{alias}': {model_name} v{version.version}")

                except Exception as alias_error:
                    # Fallback to deprecated stage API (older MLflow or no alias set)
                    logger.warning(f"Alias-based loading failed: {alias_error}")
                    logger.info(f"Falling back to stage-based loading...")

                    model_uri = f"models:/{model_name}/{stage}"
                    strategy.model = mlflow.lightgbm.load_model(model_uri)

                    versions = client.get_latest_versions(model_name, stages=[stage])

                    if not versions:
                        raise ValueError(f"No versions of model with name '{model_name}' and stage '{stage}' found")

                    version = versions[0]
            else:
                # Load specific version number
                model_uri = f"models:/{model_name}/{stage}"
                strategy.model = mlflow.lightgbm.load_model(model_uri)

                version = client.get_model_version(model_name, stage)

            run = client.get_run(version.run_id)

            # Restore ALL feature names from artifact (new method)
            # Try loading from feature_names artifact first (contains all features)
            feature_names = []
            try:
                import tempfile
                import json
                from pathlib import Path

                # Download feature_names artifact
                artifact_uri = f"{run.info.artifact_uri}/feature_names/feature_names.json"
                local_path = mlflow.artifacts.download_artifacts(artifact_uri)

                with open(local_path, 'r') as f:
                    feature_data = json.load(f)
                    feature_names = feature_data.get("feature_names", [])

                logger.info(f"Loaded {len(feature_names)} features from artifact")

            except Exception as e:
                # Fallback to old method (only gets top 20 from params)
                logger.warning(f"Could not load feature_names artifact: {e}")
                logger.warning("Falling back to loading from params (may only get top 20)")

                for i in range(1, 200):  # Check up to 200 features
                    feat_name = run.data.params.get(f"top_feature_{i}")
                    if feat_name:
                        feature_names.append(feat_name)
                    else:
                        break

            if not feature_names:
                raise ValueError(f"Could not restore feature names for model {model_name} v{version.version}")

            strategy.feature_names = feature_names
            strategy.is_trained = True

            # Load feature importance from artifact
            try:
                import json

                # List artifacts in feature_importance directory
                artifacts = client.list_artifacts(version.run_id, 'feature_importance')

                if artifacts:
                    # Get the first JSON file in the feature_importance directory
                    importance_artifact = artifacts[0]

                    # Download the artifact
                    artifact_path = f"runs:/{version.run_id}/{importance_artifact.path}"
                    local_path = mlflow.artifacts.download_artifacts(artifact_path)

                    with open(local_path, 'r') as f:
                        strategy.feature_importance = json.load(f)

                    logger.info(f"Loaded feature importance ({len(strategy.feature_importance)} features)")
                else:
                    logger.warning("No feature importance artifacts found")
                    strategy.feature_importance = None

            except Exception as e:
                logger.warning(f"Could not load feature importance: {e}")
                strategy.feature_importance = None

            # Try to parse last train date from params
            end_date_str = run.data.params.get("end_date")
            if end_date_str and end_date_str != "None":
                try:
                    strategy.last_train_date = datetime.fromisoformat(end_date_str)
                except (ValueError, TypeError):
                    strategy.last_train_date = None

            logger.info(f"✅ Loaded model: {model_name} v{version.version} ({stage})")
            logger.info(f"   Features: {len(strategy.feature_names)}")
            logger.info(f"   Last train date: {strategy.last_train_date}")

            return strategy

        except Exception as e:
            logger.error(f"Failed to load model from MLflow: {e}")
            raise

    def save_model(self, filepath: str):
        """
        Save trained model to disk (DEPRECATED - use save_to_mlflow_registry).

        Kept for backward compatibility.

        Args:
            filepath: Path to save model
        """
        logger.warning("⚠️  save_model() is deprecated. Use save_to_mlflow_registry() instead.")

        if self.model is None:
            logger.error("No model to save")
            return

        model_data = {
            "model": self.model,
            "feature_names": self.feature_names,
            "feature_importance": self.feature_importance,
            "config": self.config,
            "last_train_date": self.last_train_date
        }

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)

        logger.info(f"Model saved to {filepath} (pickle backup)")

    def load_model(self, filepath: str):
        """
        Load trained model from disk.

        Args:
            filepath: Path to load model from
        """
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)

        self.model = model_data["model"]
        self.feature_names = model_data["feature_names"]
        self.feature_importance = model_data["feature_importance"]
        self.last_train_date = model_data.get("last_train_date")

        logger.info(f"Model loaded from {filepath}")
        logger.info(f"Features: {len(self.feature_names)}")
        logger.info(f"Last train date: {self.last_train_date}")
