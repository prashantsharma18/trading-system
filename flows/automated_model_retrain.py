"""
Automated Weekly Model Retraining Flow.

Runs Monday 18:00 IST to retrain models with updated features.
Requires MANUAL APPROVAL before deploying new models.

Features:
- MLflow integration for experiment tracking
- Automatic model registration to MLflow Registry
- Manual approval gate before production deployment
- Model performance comparison with previous versions
- Automatic logging to monitoring.model_registry table
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from pathlib import Path

from prefect import flow, task, pause_flow_run
from prefect.input import RunInput

from lib.monitoring.workflow_logger import WorkflowLogger
from lib.database import init_database, close_database, db, text
from lib.mlflow_integration import MLflowTracker
from strategies.gbdt import GBDTStrategy
from lib.features.pipeline import FeaturePipeline

logger = logging.getLogger(__name__)


class ModelApprovalInput(RunInput):
    """Input schema for model approval."""
    approved: bool
    comments: Optional[str] = None


@task(name="check-feature-freshness", retries=2)
def check_feature_freshness() -> Dict[str, Any]:
    """
    Verify that features are up-to-date before training.

    Returns:
        Freshness status dict
    """
    try:
        with db.get_session() as session:
            # Check last feature generation time
            result = session.execute(text("""
                SELECT MAX(created_at) as last_feature_time
                FROM market_data.daily_features
            """))

            row = result.fetchone()
            last_feature_time = row[0] if row else None

            if last_feature_time is None:
                return {
                    "fresh": False,
                    "message": "No features found in database",
                    "last_update": None
                }

            # Features should be from this week
            age_hours = (datetime.now() - last_feature_time).total_seconds() / 3600

            if age_hours > 168:  # 7 days
                return {
                    "fresh": False,
                    "message": f"Features are {age_hours/24:.1f} days old",
                    "last_update": last_feature_time.isoformat()
                }

            return {
                "fresh": True,
                "message": f"Features are {age_hours:.1f} hours old",
                "last_update": last_feature_time.isoformat()
            }

    except Exception as e:
        logger.error(f"Failed to check feature freshness: {e}")
        return {
            "fresh": False,
            "error": str(e)
        }


@task(name="train-models", retries=1)
def train_models(
    workflow_run_id: int,
    strategy_name: str = "gbdt",
    universe_name: str = "nifty500",
    feature_version: str = "v3_full_ml"
) -> Dict[str, Any]:
    """
    Train ML models with latest features and MLflow tracking.

    Args:
        workflow_run_id: Parent workflow run ID for logging
        strategy_name: Strategy to train (default: gbdt)
        universe_name: Stock universe (default: nifty500)
        feature_version: Feature set version (default: v3_full_ml)

    Returns:
        Training results with model metrics and MLflow run ID
    """
    wf_logger = WorkflowLogger()
    mlflow_tracker = MLflowTracker()

    try:
        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_train",
            message=f"Model training started: {strategy_name} on {universe_name}",
            details={
                "strategy": strategy_name,
                "universe": universe_name,
                "feature_version": feature_version,
                "timestamp": datetime.now().isoformat()
            }
        )

        # Configure training period (last year of data)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)

        # Generate features
        pipeline = FeaturePipeline()

        # Get stock symbols based on universe
        if universe_name == "nifty500":
            from lib.config.liquidity_filter import LiquidityFilter
            liquidity_filter = LiquidityFilter()
            symbols = liquidity_filter.get_liquid_stocks(
                index_name='NIFTY 500',
                top_n=250,
                min_volume=100_000,
                min_market_cap=1000
            )
        elif universe_name == "nifty100":
            from lib.data_sources.nse_data_fetcher import NSEDataFetcher
            nse_fetcher = NSEDataFetcher()
            symbols = nse_fetcher.get_nifty100_symbols()
        else:
            raise ValueError(f"Unknown universe: {universe_name}")

        logger.info(f"Training on {len(symbols)} symbols")

        # Generate features
        features_df = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            include_cross_asset=True,
            include_regime=True,
            include_fundamentals=True
        )

        if features_df.is_empty():
            raise ValueError("No features generated")

        # Configure model based on dataset size
        num_samples = len(features_df)
        config = {
            "forecast_horizon": 5,
            "top_pct": 0.20,
            "max_positions": 20,
            "mlflow_enabled": True,
            "lgbm_params": {
                "objective": "regression",
                "metric": "rmse",
                "boosting_type": "gbdt",
                "num_leaves": 55 if num_samples > 30000 else 47,
                "learning_rate": 0.03 if num_samples > 30000 else 0.04,
                "feature_fraction": 0.8,
                "bagging_fraction": 0.8,
                "bagging_freq": 5,
                "max_depth": 8 if num_samples > 30000 else 7,
                "min_data_in_leaf": 80 if num_samples > 30000 else 50,
                "lambda_l1": 0.1,
                "lambda_l2": 0.1,
                "num_boost_round": 750,
                "early_stopping_rounds": 40,
                "verbose": 1
            }
        }

        # Train model
        strategy = GBDTStrategy(config=config)

        training_results = strategy.train_model(
            df=features_df,
            start_date=start_date,
            end_date=end_date,
            feature_version=feature_version,
            universe_name=universe_name,
            validation_split=0.2
        )

        if not training_results.get("success"):
            raise ValueError("Training failed")

        # Register model to MLflow (Staging)
        model_name = f"{strategy_name}_{universe_name}"

        model_version = strategy.save_to_mlflow_registry(
            model_name=model_name,
            stage="Staging",
            description=f"Weekly retrain: {strategy_name} on {universe_name} with {feature_version} - {datetime.now():%Y-%m-%d}"
        )

        # End MLflow run
        import mlflow
        mlflow.end_run()

        # Save backup pickle
        model_dir = Path("/app/models/saved")
        model_dir.mkdir(parents=True, exist_ok=True)
        model_path = model_dir / f"{model_name}_weekly_{datetime.now():%Y%m%d}.pkl"

        import warnings
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*save_model.*deprecated.*")
            strategy.save_model(str(model_path))

        # Helper function to convert numpy types to Python native types
        def to_python_type(value):
            """Convert numpy types to Python native types for database insertion."""
            if value is None:
                return None
            # Handle numpy types
            if hasattr(value, 'item'):  # numpy scalar
                return value.item()
            return value

        # Calculate overfitting ratio with proper type conversion
        train_rmse = training_results.get("train_rmse")
        val_rmse = training_results.get("val_rmse")
        overfitting_ratio = None
        if train_rmse and val_rmse:
            # Convert numpy types to Python float before division
            overfitting_ratio = to_python_type(val_rmse) / to_python_type(train_rmse)

        # Log to database
        with db.get_session() as session:
            session.execute(text("""
                INSERT INTO monitoring.model_registry (
                    model_name, model_version, mlflow_run_id,
                    strategy_name, universe_name, feature_version,
                    training_start_date, training_end_date,
                    num_training_samples, num_features, training_duration_sec,
                    train_rmse, val_rmse, train_mae, val_mae, correlation,
                    overfitting_ratio, deployment_status, deployment_alias,
                    model_path, description
                ) VALUES (
                    :model_name, :model_version, :mlflow_run_id,
                    :strategy_name, :universe_name, :feature_version,
                    :training_start_date, :training_end_date,
                    :num_training_samples, :num_features, :training_duration_sec,
                    :train_rmse, :val_rmse, :train_mae, :val_mae, :correlation,
                    :overfitting_ratio, :deployment_status, :deployment_alias,
                    :model_path, :description
                )
            """), {
                "model_name": model_name,
                "model_version": model_version,
                "mlflow_run_id": training_results["mlflow_run_id"],
                "strategy_name": strategy_name,
                "universe_name": universe_name,
                "feature_version": feature_version,
                "training_start_date": start_date.date(),
                "training_end_date": end_date.date(),
                "num_training_samples": to_python_type(training_results.get("num_samples")),
                "num_features": to_python_type(training_results.get("num_features")),
                "training_duration_sec": to_python_type(training_results.get("training_time_sec")),
                "train_rmse": to_python_type(training_results.get("train_rmse")),
                "val_rmse": to_python_type(training_results.get("val_rmse")),
                "train_mae": to_python_type(training_results.get("train_mae")),
                "val_mae": to_python_type(training_results.get("val_mae")),
                "correlation": to_python_type(training_results.get("correlation")),
                "overfitting_ratio": to_python_type(overfitting_ratio),
                "deployment_status": "staging",
                "deployment_alias": "staging",
                "model_path": str(model_path),
                "description": f"Weekly retrain via Prefect on {datetime.now():%Y-%m-%d}"
            })
            session.commit()

        results = {
            "success": True,
            "model_name": model_name,
            "model_version": model_version,
            "mlflow_run_id": training_results["mlflow_run_id"],
            "metrics": {
                "train_rmse": to_python_type(training_results.get("train_rmse")),
                "val_rmse": to_python_type(training_results.get("val_rmse")),
                "correlation": to_python_type(training_results.get("correlation")),
                "overfitting_ratio": overfitting_ratio
            },
            "model_path": str(model_path),
            "num_samples": to_python_type(training_results.get("num_samples")),
            "num_features": to_python_type(training_results.get("num_features"))
        }

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_train",
            message=f"Model training completed: v{model_version}",
            details=results
        )

        return results

    except Exception as e:
        logger.error(f"Model training failed: {e}", exc_info=True)

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="error",
            component="model_train",
            message=f"Model training failed: {str(e)}",
            details={"error": str(e)}
        )
        raise


@task(name="await-manual-approval")
def await_manual_approval(
    workflow_run_id: int,
    model_results: Dict[str, Any]
) -> bool:
    """
    Pause workflow and wait for manual approval.

    User must review model metrics and approve deployment.

    Args:
        workflow_run_id: Parent workflow run ID for logging
        model_results: Training results with metrics

    Returns:
        True if approved, False if rejected
    """
    wf_logger = WorkflowLogger()

    # Log approval request
    wf_logger.log_alert(
        workflow_run_id=workflow_run_id,
        alert_type="info",
        component="model_train",
        message="⏸️  MANUAL APPROVAL REQUIRED - Model ready for deployment",
        details={
            "model_version": model_results.get("model_version"),
            "metrics": model_results.get("metrics"),
            "instructions": "Review metrics and approve/reject in Prefect UI"
        }
    )

    # Request approval via Prefect UI
    approval_response = pause_flow_run(
        wait_for_input=ModelApprovalInput.with_initial_data(
            description=f"""
## Model Deployment Approval Required

**Model Version**: {model_results.get('model_version')}

**Metrics**:
- Train Accuracy: {model_results.get('metrics', {}).get('train_accuracy', 'N/A')}
- Validation Accuracy: {model_results.get('metrics', {}).get('val_accuracy', 'N/A')}
- Sharpe Ratio: {model_results.get('metrics', {}).get('sharpe_ratio', 'N/A')}

**Model Path**: {model_results.get('model_path')}

Please review the model performance and decide whether to deploy to production.
            """,
            approved=False
        )
    )

    approved = approval_response.approved
    comments = approval_response.comments

    # Log approval decision
    wf_logger.log_alert(
        workflow_run_id=workflow_run_id,
        alert_type="info",
        component="model_train",
        message=f"Model {'APPROVED' if approved else 'REJECTED'} for deployment",
        details={
            "approved": approved,
            "comments": comments,
            "model_version": model_results.get("model_version")
        }
    )

    return approved


@task(name="deploy-model", retries=1)
def deploy_model(
    workflow_run_id: int,
    model_results: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Deploy approved model to production.

    Promotes model from Staging to Production in MLflow Registry.
    Updates deployment status in monitoring.model_registry table.

    Args:
        workflow_run_id: Parent workflow run ID for logging
        model_results: Training results with model name and version

    Returns:
        Deployment status dict
    """
    wf_logger = WorkflowLogger()
    mlflow_tracker = MLflowTracker()

    try:
        model_name = model_results.get("model_name")
        model_version = model_results.get("model_version")

        # Promote to production in MLflow
        mlflow_tracker.promote_to_production(
            model_name=model_name,
            version=model_version,
            archive_existing=True  # Archive previous production models
        )

        # Update database
        with db.get_session() as session:
            session.execute(text("""
                UPDATE monitoring.model_registry
                SET deployment_status = 'production',
                    deployment_alias = 'production',
                    deployed_at = NOW(),
                    deployed_by = 'prefect_automated',
                    updated_at = NOW()
                WHERE model_name = :model_name
                  AND model_version = :model_version
            """), {
                "model_name": model_name,
                "model_version": model_version
            })
            session.commit()

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_deploy",
            message=f"✅ Model {model_name} v{model_version} deployed to PRODUCTION",
            details={
                "model_name": model_name,
                "model_version": model_version,
                "deployed_at": datetime.now().isoformat(),
                "mlflow_uri": f"http://localhost:5000/#/models/{model_name}/versions/{model_version}"
            }
        )

        return {
            "success": True,
            "model_name": model_name,
            "model_version": model_version,
            "deployment_status": "production",
            "deployed_at": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Model deployment failed: {e}", exc_info=True)

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="error",
            component="model_deploy",
            message=f"Model deployment failed: {str(e)}",
            details={"error": str(e)}
        )
        raise


@flow(
    name="weekly-model-retrain",
    log_prints=True,
    description="Weekly model retraining with manual approval gate"
)
def weekly_model_retrain_flow(
    strategy_name: str = "gbdt",
    universe_name: str = "nifty500",
    feature_version: str = "v3_full_ml"
) -> Dict[str, Any]:
    """
    Main flow for weekly model retraining.

    Steps:
    1. Check feature freshness
    2. Train models
    3. **PAUSE for manual approval** ⏸️
    4. Deploy if approved

    Args:
        strategy_name: Strategy to train (default: gbdt)
        universe_name: Stock universe (nifty100, nifty500, etc.)
        feature_version: Feature set version (v1_baseline, v3_full_ml, etc.)

    Returns:
        Flow execution summary
    """
    wf_logger = WorkflowLogger()

    init_database()

    workflow_run_id = wf_logger.log_flow_start(
        flow_name="weekly-model-retrain",
        parameters={
            "strategy_name": strategy_name,
            "universe_name": universe_name,
            "feature_version": feature_version
        }
    )

    logger.info("=" * 80)
    logger.info("WEEKLY MODEL RETRAIN FLOW STARTED")
    logger.info("=" * 80)
    logger.info(f"Strategy: {strategy_name}")
    logger.info(f"Universe: {universe_name}")
    logger.info(f"Feature Version: {feature_version}")
    logger.info("=" * 80)

    try:
        # Task 1: Check feature freshness
        freshness = check_feature_freshness()

        if not freshness.get("fresh"):
            wf_logger.log_alert(
                workflow_run_id=workflow_run_id,
                alert_type="warning",
                component="validation",
                message="Features not fresh - continuing anyway",
                details=freshness
            )
            # Continue with warning (user preference)

        # Task 2: Train models with configured parameters
        model_results = train_models(
            workflow_run_id=workflow_run_id,
            strategy_name=strategy_name,
            universe_name=universe_name,
            feature_version=feature_version
        )

        if not model_results.get("success"):
            wf_logger.log_flow_complete(
                workflow_run_id=workflow_run_id,
                status="failed",
                error_message="Model training failed"
            )
            close_database()
            return {"success": False, "error": "Training failed"}

        # Task 3: MANUAL APPROVAL GATE ⏸️
        approved = await_manual_approval(workflow_run_id, model_results)

        if not approved:
            # User rejected deployment
            result = {
                "success": True,
                "status": "completed_no_deployment",
                "message": "Model trained but deployment rejected by user",
                "model_results": model_results
            }

            wf_logger.log_flow_complete(
                workflow_run_id=workflow_run_id,
                status="completed",
                result=result
            )

            close_database()
            return result

        # Task 4: Deploy approved model
        deployment_result = deploy_model(workflow_run_id, model_results)

        result = {
            "success": True,
            "status": "completed_deployed",
            "message": "Model trained and deployed successfully",
            "model_results": model_results,
            "deployment": deployment_result
        }

        wf_logger.log_flow_complete(
            workflow_run_id=workflow_run_id,
            status="completed",
            result=result
        )

        close_database()
        return result

    except Exception as e:
        logger.error(f"Flow failed: {e}", exc_info=True)

        wf_logger.log_flow_complete(
            workflow_run_id=workflow_run_id,
            status="failed",
            error_message=str(e)
        )

        close_database()
        raise


if __name__ == "__main__":
    """
    Example usage:
        # Default: GBDT on Nifty 500 with v3_full_ml features
        python flows/automated_model_retrain.py

        # Custom configuration:
        python flows/automated_model_retrain.py --strategy gbdt --universe nifty100 --features v1_baseline
    """
    import argparse

    parser = argparse.ArgumentParser(description="Weekly model retraining flow")
    parser.add_argument(
        "--strategy",
        default="gbdt",
        help="Strategy name (default: gbdt)"
    )
    parser.add_argument(
        "--universe",
        default="nifty500",
        help="Stock universe (default: nifty500)"
    )
    parser.add_argument(
        "--features",
        default="v3_full_ml",
        help="Feature set version (default: v3_full_ml)"
    )

    args = parser.parse_args()

    logger.info("Starting weekly model retrain flow...")
    logger.info(f"Strategy: {args.strategy}")
    logger.info(f"Universe: {args.universe}")
    logger.info(f"Features: {args.features}")

    # Run the flow
    result = weekly_model_retrain_flow(
        strategy_name=args.strategy,
        universe_name=args.universe,
        feature_version=args.features
    )

    if result.get("success"):
        logger.info(f"✅ Flow completed successfully: {result.get('status')}")
        logger.info(f"   Message: {result.get('message')}")

        if "model_results" in result:
            model_info = result["model_results"]
            logger.info(f"   Model: {model_info.get('model_name')} v{model_info.get('model_version')}")
            logger.info(f"   Validation RMSE: {model_info.get('metrics', {}).get('val_rmse'):.4f}")
            logger.info(f"   MLflow UI: http://localhost:5000")
    else:
        logger.error(f"❌ Flow failed: {result.get('error')}")
        sys.exit(1)
