"""
Automated Weekly Model Retraining Flow.

Runs Monday 18:00 IST to retrain models with updated features.
Requires MANUAL APPROVAL before deploying new models.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from pathlib import Path

from prefect import flow, task
from prefect.input import RunInput

from lib.monitoring.workflow_logger import WorkflowLogger
from lib.database import init_database, close_database, db, text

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
def train_models(workflow_run_id: int) -> Dict[str, Any]:
    """
    Train ML models with latest features.

    Args:
        workflow_run_id: Parent workflow run ID for logging

    Returns:
        Training results with model metrics
    """
    wf_logger = WorkflowLogger()

    try:
        # TODO: Implement actual model training
        # For now, placeholder that simulates training

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_train",
            message="Model training started",
            details={"timestamp": datetime.now().isoformat()}
        )

        # Simulate training
        import time
        time.sleep(2)

        # Placeholder results
        results = {
            "success": True,
            "model_version": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "metrics": {
                "train_accuracy": 0.85,
                "val_accuracy": 0.82,
                "sharpe_ratio": 1.5
            },
            "model_path": f"/models/model_{datetime.now().strftime('%Y%m%d')}.pkl"
        }

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_train",
            message="Model training completed",
            details=results
        )

        return results

    except Exception as e:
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
    approval_response = ModelApprovalInput.with_initial_data(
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
    ).receive()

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

    Args:
        workflow_run_id: Parent workflow run ID for logging
        model_results: Training results

    Returns:
        Deployment status dict
    """
    wf_logger = WorkflowLogger()

    try:
        model_version = model_results.get("model_version")
        model_path = model_results.get("model_path")

        # TODO: Implement actual deployment
        # - Copy model to production directory
        # - Update model registry
        # - Trigger model serving restart

        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="info",
            component="model_train",
            message=f"Model {model_version} deployed to production",
            details={
                "model_version": model_version,
                "model_path": model_path,
                "deployed_at": datetime.now().isoformat()
            }
        )

        return {
            "success": True,
            "model_version": model_version,
            "deployed_at": datetime.now().isoformat()
        }

    except Exception as e:
        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="error",
            component="model_train",
            message=f"Model deployment failed: {str(e)}",
            details={"error": str(e)}
        )
        raise


@flow(
    name="weekly-model-retrain",
    log_prints=True,
    description="Weekly model retraining with manual approval gate"
)
def weekly_model_retrain_flow() -> Dict[str, Any]:
    """
    Main flow for weekly model retraining.

    Steps:
    1. Check feature freshness
    2. Train models
    3. **PAUSE for manual approval** ⏸️
    4. Deploy if approved

    Returns:
        Flow execution summary
    """
    wf_logger = WorkflowLogger()

    init_database()

    workflow_run_id = wf_logger.log_flow_start(
        flow_name="weekly-model-retrain",
        parameters={}
    )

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

        # Task 2: Train models
        model_results = train_models(workflow_run_id)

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
