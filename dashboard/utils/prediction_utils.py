"""
Utility functions for stock predictions in Streamlit dashboard.
"""
import sys
from pathlib import Path

# Add parent directory to path for lib access
sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import polars as pl
import mlflow
from mlflow.tracking import MlflowClient

from strategies.gbdt import GBDTStrategy
from lib.features.pipeline import FeaturePipeline
from lib.config.liquidity_filter import LiquidityFilter
from lib.data_sources.nse_data_fetcher import NSEDataFetcher
from lib.database import init_database


def get_available_models() -> List[str]:
    """
    Get list of available models from MLflow Registry.

    Returns:
        List of model names (e.g., ['gbdt_nifty500', 'gbdt_nifty100'])
    """
    client = MlflowClient(tracking_uri="http://mlflow:5000")

    try:
        # Get all registered models
        models = client.search_registered_models()
        model_names = [model.name for model in models]

        # Filter for GBDT models
        gbdt_models = [name for name in model_names if name.startswith('gbdt_')]

        return sorted(gbdt_models) if gbdt_models else ["gbdt_nifty500", "gbdt_nifty100"]

    except Exception as e:
        print(f"Error fetching models: {e}")
        return ["gbdt_nifty500", "gbdt_nifty100"]  # Fallback


def get_model_versions(model_name: str) -> List[Dict[str, Any]]:
    """
    Get all versions for a specific model.

    Args:
        model_name: Name of the model

    Returns:
        List of version info dicts
    """
    client = MlflowClient(tracking_uri="http://mlflow:5000")

    try:
        versions = client.search_model_versions(f"name='{model_name}'")

        return [
            {
                "version": v.version,
                "stage": v.current_stage,
                "aliases": v.aliases,
                "created_at": datetime.fromtimestamp(v.creation_timestamp / 1000)
            }
            for v in versions
        ]

    except Exception as e:
        print(f"Error fetching versions: {e}")
        return []


def generate_predictions(
    model_name: str,
    stage: str = "Production",
    top_n: int = 20,
    prediction_date: Optional[datetime] = None
) -> Dict[str, Any]:
    """
    Generate stock predictions using trained model.

    This is the core prediction function that:
    1. Loads model from MLflow
    2. Generates features
    3. Produces predictions
    4. Returns results with metadata

    Args:
        model_name: Model name from MLflow Registry
        stage: "Production" or "Staging"
        top_n: Number of top stocks to return
        prediction_date: Date for predictions (default: latest)

    Returns:
        Dictionary with:
        - signals: List of Signal objects
        - model_version: Model version used
        - model_name: Model name
        - feature_importance: Dict of feature importances
        - num_features: Number of features
        - val_rmse: Validation RMSE
        - correlation: Prediction correlation
        - generated_at: Timestamp
    """
    # Initialize database
    init_database()

    # Set prediction date
    if prediction_date is None:
        prediction_date = datetime.now()

    # Load model from MLflow
    try:
        # Handle "latest" by getting the most recent version
        if stage == "latest":
            client = MlflowClient(tracking_uri="http://mlflow:5000")
            versions = client.search_model_versions(f"name='{model_name}'")
            if not versions:
                raise ValueError(f"No versions found for model '{model_name}'")
            # Get the latest version (highest version number)
            latest_version = max([int(v.version) for v in versions])
            stage = str(latest_version)

        strategy = GBDTStrategy.load_from_mlflow_registry(
            model_name=model_name,
            stage=stage
        )
    except Exception as e:
        raise ValueError(
            f"Failed to load model '{model_name}' ({stage}). "
            f"Please check MLflow UI (http://localhost:5000) to verify model exists. "
            f"Error: {str(e)}"
        )

    # Get stock universe based on model name
    if "nifty500" in model_name.lower():
        liquidity_filter = LiquidityFilter()
        symbols = liquidity_filter.get_liquid_stocks(
            index_name='NIFTY 500',
            top_n=250,
            min_volume=100_000,
            min_market_cap=1000
        )
    elif "nifty100" in model_name.lower():
        nse_fetcher = NSEDataFetcher()
        symbols = nse_fetcher.get_nifty100_symbols()
    else:
        raise ValueError(f"Unknown universe in model name: {model_name}")

    # Generate features
    end_date = prediction_date
    start_date = end_date - timedelta(days=365)

    pipeline = FeaturePipeline()

    features_df = pipeline.generate_all_features(
        start_date=start_date,
        end_date=end_date,
        symbols=symbols,
        include_cross_asset=True,
        include_regime=True,
        include_fundamentals=True
    )

    if features_df.is_empty():
        raise ValueError("No features generated - check database connection and data availability")

    # Filter to latest date
    latest_date = features_df["time"].max()
    features_latest = features_df.filter(pl.col("time") == latest_date)

    # Generate predictions
    signals = strategy.generate_signals(
        df=features_latest,
        date=latest_date.to_py() if hasattr(latest_date, 'to_py') else latest_date
    )

    if not signals:
        raise ValueError("No predictions generated - check liquidity filters and feature quality")

    # Limit to top N
    top_signals = signals[:top_n]

    # Get model metadata from MLflow
    client = MlflowClient(tracking_uri="http://mlflow:5000")

    # Get model version
    if stage in ["Production", "Staging"]:
        try:
            model_version_obj = client.get_model_version_by_alias(
                model_name, stage.lower()
            )
            model_version = model_version_obj.version
            run_id = model_version_obj.run_id
        except Exception:
            # Fallback to stage-based lookup
            versions = client.get_latest_versions(model_name, stages=[stage])
            if not versions:
                raise ValueError(f"No {stage} version found for {model_name}")
            model_version = versions[0].version
            run_id = versions[0].run_id
    else:
        # stage is version number
        model_version = stage
        model_version_obj = client.get_model_version(model_name, stage)
        run_id = model_version_obj.run_id

    # Get run metrics
    run = client.get_run(run_id)
    val_rmse = run.data.metrics.get("val_rmse", 0)
    correlation = run.data.metrics.get("correlation", 0)

    # Get feature importance from strategy
    feature_importance = strategy.feature_importance if hasattr(strategy, 'feature_importance') else {}

    return {
        "signals": top_signals,
        "model_name": model_name,
        "model_version": model_version,
        "feature_importance": feature_importance,
        "num_features": len(strategy.feature_names),
        "val_rmse": val_rmse,
        "correlation": correlation,
        "generated_at": datetime.now(),
        "prediction_date": latest_date
    }


def get_feature_importance(model_name: str, version: str) -> Dict[str, float]:
    """
    Get feature importance from MLflow artifact.

    Args:
        model_name: Model name
        version: Model version

    Returns:
        Dict mapping feature names to importance scores
    """
    client = MlflowClient(tracking_uri="http://mlflow:5000")

    try:
        # Get model version
        model_version = client.get_model_version(model_name, version)
        run_id = model_version.run_id

        # Download feature importance artifact
        artifact_uri = f"runs:/{run_id}/feature_importance/feature_importance.json"

        import json
        local_path = mlflow.artifacts.download_artifacts(artifact_uri)

        with open(local_path, 'r') as f:
            feature_importance = json.load(f)

        return feature_importance

    except Exception as e:
        print(f"Error loading feature importance: {e}")
        return {}
