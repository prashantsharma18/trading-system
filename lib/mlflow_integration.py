"""
MLflow Integration for Trading System.

Provides centralized MLflow wrapper for:
- Experiment tracking (params, metrics, artifacts)
- Model registry (staging/production workflow)
- Feature set versioning
- Integration with WorkflowLogger

Usage:
    # Training
    tracker = MLflowTracker()
    run_id = tracker.start_training_run("gbdt", "nifty500", "v3_full_ml", params)
    tracker.log_training_metrics(...)
    tracker.log_feature_importance(...)
    version = tracker.register_model(model, "gbdt_nifty500", stage="Staging")

    # Loading
    model = tracker.load_production_model("gbdt_nifty500")

    # Deployment
    tracker.promote_to_production("gbdt_nifty500", version="3")
"""

import logging
import json
import tempfile
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path

import mlflow
import mlflow.lightgbm
from mlflow.tracking import MlflowClient

logger = logging.getLogger(__name__)


class MLflowTracker:
    """
    Central MLflow integration for trading system.

    Provides experiment tracking, model registry, and feature versioning.
    """

    def __init__(self, tracking_uri: str = "http://mlflow:5000"):
        """
        Initialize MLflow tracker.

        Args:
            tracking_uri: MLflow tracking server URI
        """
        self.tracking_uri = tracking_uri
        mlflow.set_tracking_uri(tracking_uri)
        self.client = MlflowClient(tracking_uri=tracking_uri)

    def start_training_run(
        self,
        strategy_name: str,
        universe: str,
        feature_version: str,
        params: Dict[str, Any]
    ) -> str:
        """
        Start MLflow run for model training.

        Args:
            strategy_name: Strategy identifier (e.g., "gbdt", "momentum")
            universe: Stock universe (e.g., "nifty100", "nifty500")
            feature_version: Feature set version (e.g., "v3_full_ml")
            params: All hyperparameters to log

        Returns:
            run_id for later reference
        """
        # Create experiment name: strategy_universe_features
        experiment_name = f"{strategy_name}_{universe}_{feature_version}"
        mlflow.set_experiment(experiment_name)

        # Start run with timestamp
        run = mlflow.start_run(run_name=f"train_{datetime.now():%Y%m%d_%H%M%S}")

        # Log core parameters
        mlflow.log_param("strategy", strategy_name)
        mlflow.log_param("universe", universe)
        mlflow.log_param("feature_version", feature_version)

        # Log all hyperparameters (flatten nested dicts)
        self._log_params_recursive(params)

        logger.info(f"Started MLflow run: {run.info.run_id} in experiment '{experiment_name}'")

        return run.info.run_id

    def _log_params_recursive(self, params: Dict[str, Any], prefix: str = ""):
        """
        Recursively log parameters, flattening nested dictionaries.

        Args:
            params: Parameters dictionary (may be nested)
            prefix: Prefix for nested keys
        """
        for key, value in params.items():
            param_name = f"{prefix}{key}" if prefix else key

            if isinstance(value, dict):
                # Recursively handle nested dicts
                self._log_params_recursive(value, prefix=f"{param_name}.")
            elif isinstance(value, (list, tuple)):
                # Convert lists to strings
                mlflow.log_param(param_name, str(value))
            elif isinstance(value, (int, float, str, bool)):
                # Log primitive types directly
                mlflow.log_param(param_name, value)
            else:
                # Convert other types to string
                mlflow.log_param(param_name, str(value))

    def log_training_metrics(
        self,
        train_rmse: float,
        val_rmse: float,
        train_mae: float,
        val_mae: float,
        correlation: float,
        training_time_sec: float,
        num_samples: int,
        num_features: int
    ):
        """
        Log training metrics to current MLflow run.

        Args:
            train_rmse: Training RMSE
            val_rmse: Validation RMSE
            train_mae: Training MAE
            val_mae: Validation MAE
            correlation: Prediction-actual correlation
            training_time_sec: Training duration in seconds
            num_samples: Total number of samples
            num_features: Number of features used
        """
        metrics = {
            "train_rmse": train_rmse,
            "val_rmse": val_rmse,
            "train_mae": train_mae,
            "val_mae": val_mae,
            "correlation": correlation,
            "overfitting_ratio": val_rmse / train_rmse if train_rmse > 0 else 0,
            "training_time_sec": training_time_sec,
            "num_samples": num_samples,
            "num_features": num_features
        }

        mlflow.log_metrics(metrics)

        logger.info(f"Logged metrics: RMSE {train_rmse:.4f}→{val_rmse:.4f}, "
                   f"Corr {correlation:.3f}, Time {training_time_sec:.1f}s")

    def log_feature_importance(
        self,
        feature_importance: Dict[str, float],
        top_n: int = 20
    ):
        """
        Log feature importance to MLflow.

        Logs top N features as parameters and full importance as artifact.

        Args:
            feature_importance: Dict mapping feature names to importance values
            top_n: Number of top features to log as parameters (default: 20)
        """
        # Sort features by importance
        sorted_features = sorted(
            feature_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )

        # Log top N as parameters (for UI display)
        for rank, (feat, imp) in enumerate(sorted_features[:top_n], 1):
            mlflow.log_param(f"top_feature_{rank}", feat)
            mlflow.log_metric(f"importance_{feat}", float(imp))

        # CRITICAL: Log ALL feature names for model loading
        feature_names_list = list(feature_importance.keys())

        # Use a fixed filename for easier loading
        temp_dir = tempfile.mkdtemp()
        feature_names_path = Path(temp_dir) / "feature_names.json"

        try:
            with open(feature_names_path, 'w') as f:
                json.dump({
                    "feature_names": feature_names_list,
                    "num_features": len(feature_names_list)
                }, f, indent=2)

            mlflow.log_artifact(str(feature_names_path), artifact_path="feature_names")
            logger.info(f"Logged all {len(feature_names_list)} feature names to feature_names/feature_names.json")
        finally:
            feature_names_path.unlink(missing_ok=True)
            Path(temp_dir).rmdir()

        # Save full importance as artifact
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(feature_importance, f, indent=2)
            temp_path = f.name

        try:
            mlflow.log_artifact(temp_path, artifact_path="feature_importance")
            logger.info(f"Logged feature importance: {len(feature_importance)} features, top: {sorted_features[0][0]}")
        finally:
            Path(temp_path).unlink()

    def register_model(
        self,
        model,
        model_name: str,
        stage: str = "Staging",
        description: Optional[str] = None
    ) -> str:
        """
        Register model to MLflow Model Registry.

        Args:
            model: LightGBM model or sklearn-compatible model
            model_name: Registry name (e.g., "gbdt_nifty500")
            stage: Initial stage - "Staging", "Production", or "None" (default: "Staging")
            description: Optional model description

        Returns:
            model_version (e.g., "3")
        """
        # Log model to current run (using 'name' instead of deprecated 'artifact_path')
        model_info = mlflow.lightgbm.log_model(
            lgb_model=model,
            artifact_path="model",  # Still required internally, but using new API pattern
            registered_model_name=model_name
        )

        # Get version number
        model_version = model_info.registered_model_version

        # Set alias instead of deprecated stage transition (MLflow 2.9+)
        # For backward compatibility, we still support stage parameter but use aliases
        if stage and stage != "None":
            try:
                # Try new alias API (MLflow 2.9+)
                self.client.set_registered_model_alias(
                    name=model_name,
                    alias=stage.lower(),  # "staging" or "production"
                    version=model_version
                )
                logger.info(f"Set alias '{stage.lower()}' for {model_name} v{model_version}")
            except AttributeError:
                # Fallback to deprecated stage API for older MLflow versions
                self.client.transition_model_version_stage(
                    name=model_name,
                    version=model_version,
                    stage=stage
                )
                logger.info(f"Transitioned {model_name} v{model_version} to {stage} (deprecated API)")

        # Update description if provided
        if description:
            self.client.update_model_version(
                name=model_name,
                version=model_version,
                description=description
            )

        logger.info(f"Registered model: {model_name} v{model_version}")

        return model_version

    def load_production_model(self, model_name: str):
        """
        Load latest production model from registry.

        Uses alias-based loading (MLflow 2.9+) with fallback to stage-based loading.

        Args:
            model_name: Model registry name (e.g., "gbdt_nifty500")

        Returns:
            Loaded LightGBM model
        """
        try:
            # Try loading with alias (MLflow 2.9+)
            model_uri = f"models:/{model_name}@production"
            model = mlflow.lightgbm.load_model(model_uri)
            logger.info(f"Loaded production model: {model_name} (via alias)")
            return model
        except Exception as alias_error:
            # Fallback to deprecated stage-based loading
            try:
                model_uri = f"models:/{model_name}/Production"
                model = mlflow.lightgbm.load_model(model_uri)
                logger.info(f"Loaded production model: {model_name} (via stage)")
                return model
            except Exception as stage_error:
                logger.error(f"Failed to load production model {model_name}: {stage_error}")
                raise

    def load_model_by_version(self, model_name: str, version: str):
        """
        Load specific model version from registry.

        Args:
            model_name: Model registry name
            version: Version number (e.g., "3")

        Returns:
            Loaded LightGBM model
        """
        model_uri = f"models:/{model_name}/{version}"

        try:
            model = mlflow.lightgbm.load_model(model_uri)
            logger.info(f"Loaded model: {model_name} v{version}")
            return model
        except Exception as e:
            logger.error(f"Failed to load model {model_name} v{version}: {e}")
            raise

    def promote_to_production(
        self,
        model_name: str,
        version: str,
        archive_existing: bool = True
    ):
        """
        Promote model to production.

        Uses alias-based promotion (MLflow 2.9+) with fallback to stage-based promotion.

        Args:
            model_name: Model registry name
            version: Version number to promote
            archive_existing: Remove production alias from existing models (default: True)
        """
        try:
            # Try new alias API (MLflow 2.9+)
            try:
                if archive_existing:
                    # Remove production alias from any existing version
                    try:
                        self.client.delete_registered_model_alias(
                            name=model_name,
                            alias="production"
                        )
                        logger.info(f"Removed 'production' alias from previous version")
                    except Exception:
                        pass  # No existing production alias

                # Set production alias to new version
                self.client.set_registered_model_alias(
                    name=model_name,
                    alias="production",
                    version=version
                )
                logger.info(f"Promoted to production: {model_name} v{version} (via alias)")

            except AttributeError:
                # Fallback to deprecated stage API
                if archive_existing:
                    prod_models = self.client.get_latest_versions(
                        model_name,
                        stages=["Production"]
                    )
                    for model in prod_models:
                        self.client.transition_model_version_stage(
                            name=model_name,
                            version=model.version,
                            stage="Archived"
                        )
                        logger.info(f"Archived previous production model: {model_name} v{model.version}")

                # Promote new version to production
                self.client.transition_model_version_stage(
                    name=model_name,
                    version=version,
                    stage="Production"
                )
                logger.info(f"Promoted to production: {model_name} v{version} (via stage)")

        except Exception as e:
            logger.error(f"Failed to promote model to production: {e}")
            raise

    def get_model_metadata(self, model_name: str, stage: str = "Production") -> Dict[str, Any]:
        """
        Get metadata about a model version.

        Args:
            model_name: Model registry name
            stage: Stage to query (Production, Staging, Archived)

        Returns:
            Dictionary with model metadata
        """
        try:
            versions = self.client.get_latest_versions(model_name, stages=[stage])

            if not versions:
                return {"error": f"No {stage} model found for {model_name}"}

            version = versions[0]
            run = self.client.get_run(version.run_id)

            return {
                "model_name": model_name,
                "version": version.version,
                "stage": version.current_stage,
                "run_id": version.run_id,
                "created_at": datetime.fromtimestamp(version.creation_timestamp / 1000),
                "description": version.description,
                "metrics": dict(run.data.metrics),
                "params": dict(run.data.params)
            }

        except Exception as e:
            logger.error(f"Failed to get model metadata: {e}")
            return {"error": str(e)}


class FeatureSetVersioning:
    """
    Feature set version management.

    Enables reproducible experiments with different feature combinations.
    """

    # Predefined feature set configurations
    FEATURE_SETS = {
        "v1_baseline": {
            "description": "Baseline technical + cross-asset features",
            "rationale": "Minimal feature set for baseline performance",
            "include": {
                "technical": True,
                "cross_asset": True,
                "regime": False,
                "fundamentals": False,
                "analyst": False,
                "sentiment": False
            },
            "expected_count": 50,
            "recommended_for": "Quick training, baseline comparison"
        },
        "v2_with_regime": {
            "description": "Baseline + regime detection features",
            "rationale": "Add HMM regime features for market state awareness",
            "include": {
                "technical": True,
                "cross_asset": True,
                "regime": True,
                "fundamentals": False,
                "analyst": False,
                "sentiment": False
            },
            "expected_count": 55,
            "recommended_for": "Regime-aware trading strategies"
        },
        "v3_full_ml": {
            "description": "Full ML features (no analyst/sentiment)",
            "rationale": "Best balance of feature coverage and data availability",
            "include": {
                "technical": True,
                "cross_asset": True,
                "regime": True,
                "fundamentals": True,
                "analyst": False,
                "sentiment": False
            },
            "expected_count": 93,
            "recommended_for": "Production use (default)"
        },
        "v4_complete": {
            "description": "All available features (sparse data for some stocks)",
            "rationale": "Maximum feature coverage (some stocks have missing data)",
            "include": {
                "technical": True,
                "cross_asset": True,
                "regime": True,
                "fundamentals": True,
                "analyst": True,
                "sentiment": True
            },
            "expected_count": 110,
            "recommended_for": "Experimental - high null rate for analyst/sentiment"
        },
        "v5_technical_only": {
            "description": "Technical indicators only",
            "rationale": "Pure price/volume technical analysis",
            "include": {
                "technical": True,
                "cross_asset": False,
                "regime": False,
                "fundamentals": False,
                "analyst": False,
                "sentiment": False
            },
            "expected_count": 30,
            "recommended_for": "Testing importance of cross-asset features"
        }
    }

    @classmethod
    def get_feature_config(cls, version: str) -> Dict:
        """
        Get feature set configuration.

        Args:
            version: Feature set version (e.g., "v3_full_ml")

        Returns:
            Configuration dictionary

        Raises:
            ValueError: If version is unknown
        """
        if version not in cls.FEATURE_SETS:
            available = ", ".join(cls.FEATURE_SETS.keys())
            raise ValueError(f"Unknown feature version: {version}. Available: {available}")
        return cls.FEATURE_SETS[version]

    @classmethod
    def list_versions(cls) -> List[str]:
        """
        List all available feature set versions.

        Returns:
            List of version identifiers
        """
        return list(cls.FEATURE_SETS.keys())

    @classmethod
    def log_feature_set_to_mlflow(cls, version: str):
        """
        Log feature set configuration to current MLflow run.

        Args:
            version: Feature set version
        """
        config = cls.get_feature_config(version)

        mlflow.log_param("feature_set_version", version)
        mlflow.log_param("feature_set_description", config["description"])
        mlflow.log_param("feature_set_expected_count", config["expected_count"])

        # Log each feature category flag
        for category, enabled in config["include"].items():
            mlflow.log_param(f"features_{category}", enabled)

        logger.info(f"Logged feature set: {version} - {config['description']}")

    @classmethod
    def describe(cls, version: str) -> str:
        """
        Get human-readable description of feature set.

        Args:
            version: Feature set version

        Returns:
            Formatted description string
        """
        config = cls.get_feature_config(version)
        enabled_features = [k for k, v in config["include"].items() if v]

        return f"""
Feature Set: {version}
Description: {config['description']}
Rationale: {config['rationale']}
Enabled: {', '.join(enabled_features)}
Expected Count: ~{config['expected_count']} features
Recommended For: {config['recommended_for']}
        """.strip()
