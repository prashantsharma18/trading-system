"""
Database-backed workflow logger.
Logs all workflow execution to monitoring schema.
"""

import logging
import json
from typing import Optional, Dict, Any
from datetime import datetime
from contextlib import contextmanager

from lib.database import db, text

logger = logging.getLogger(__name__)


class WorkflowLogger:
    """
    Database logger for Prefect workflows.

    Provides database-only logging per user preference (no email/Slack).
    Supports continue-on-warning error handling strategy.
    """

    def __init__(self):
        """Initialize workflow logger."""
        try:
            # Try to import Prefect logger (may not be available in all contexts)
            from prefect import get_run_logger
            self.prefect_logger = get_run_logger()
        except Exception as e:
            logger.debug(f"Prefect logger not available, using standard logger: {e}")
            self.prefect_logger = logger

    def log_flow_start(self, flow_name: str, parameters: Dict[str, Any]) -> int:
        """
        Log workflow start to database.

        Args:
            flow_name: Name of the Prefect flow
            parameters: Flow parameters as dict

        Returns:
            workflow_run_id for subsequent logging
        """
        try:
            # Try to get Prefect run ID
            run_id = self._get_flow_run_id()

            # Convert parameters to JSON-serializable format
            params_json = json.dumps(parameters, default=str)

            with db.get_session() as session:
                result = session.execute(text("""
                    INSERT INTO monitoring.workflow_runs
                        (flow_name, run_id, status, parameters, started_at)
                    VALUES
                        (:flow_name, :run_id, 'running', :parameters::jsonb, NOW())
                    RETURNING id
                """), {
                    "flow_name": flow_name,
                    "run_id": run_id,
                    "parameters": params_json
                })

                workflow_run_id = result.scalar()
                session.commit()

            self.prefect_logger.info(f"Started workflow: {flow_name} (db_id={workflow_run_id})")
            return workflow_run_id

        except Exception as e:
            logger.error(f"Failed to log flow start: {e}")
            # Return -1 to indicate logging failure (continue execution anyway)
            return -1

    def log_flow_complete(
        self,
        workflow_run_id: int,
        status: str,
        result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ):
        """
        Log workflow completion.

        Args:
            workflow_run_id: Database ID from log_flow_start
            status: Completion status ('completed', 'failed', 'warning')
            result: Optional result dict
            error_message: Optional error message if failed
        """
        if workflow_run_id < 0:
            # Logging was disabled, skip
            return

        try:
            # Convert result to JSON-serializable format
            result_json = json.dumps(result, default=str) if result else None

            with db.get_session() as session:
                session.execute(text("""
                    UPDATE monitoring.workflow_runs
                    SET status = :status,
                        completed_at = NOW(),
                        duration_seconds = EXTRACT(EPOCH FROM (NOW() - started_at))::INTEGER,
                        result = :result::jsonb,
                        error_message = :error_message
                    WHERE id = :id
                """), {
                    "id": workflow_run_id,
                    "status": status,
                    "result": result_json,
                    "error_message": error_message
                })
                session.commit()

            self.prefect_logger.info(f"Completed workflow (db_id={workflow_run_id}, status={status})")

        except Exception as e:
            logger.error(f"Failed to log flow completion: {e}")

    def log_task_start(
        self,
        workflow_run_id: int,
        task_name: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Log task start.

        Args:
            workflow_run_id: Parent workflow run ID
            task_name: Name of the task
            metadata: Optional metadata dict

        Returns:
            task_id for subsequent logging
        """
        if workflow_run_id < 0:
            return -1

        try:
            # Try to get Prefect task run ID
            task_run_id = self._get_task_run_id()

            # Convert metadata to JSON
            metadata_json = json.dumps(metadata, default=str) if metadata else None

            with db.get_session() as session:
                result = session.execute(text("""
                    INSERT INTO monitoring.task_runs
                        (workflow_run_id, task_name, task_run_id, status, metadata, started_at)
                    VALUES
                        (:workflow_run_id, :task_name, :task_run_id, 'running', :metadata::jsonb, NOW())
                    RETURNING id
                """), {
                    "workflow_run_id": workflow_run_id,
                    "task_name": task_name,
                    "task_run_id": task_run_id,
                    "metadata": metadata_json
                })

                task_id = result.scalar()
                session.commit()

            return task_id

        except Exception as e:
            logger.error(f"Failed to log task start: {e}")
            return -1

    def log_task_complete(
        self,
        task_id: int,
        status: str,
        retry_count: int = 0,
        error_message: Optional[str] = None
    ):
        """
        Log task completion.

        Args:
            task_id: Database ID from log_task_start
            status: Completion status ('completed', 'failed')
            retry_count: Number of retries attempted
            error_message: Optional error message if failed
        """
        if task_id < 0:
            return

        try:
            with db.get_session() as session:
                session.execute(text("""
                    UPDATE monitoring.task_runs
                    SET status = :status,
                        completed_at = NOW(),
                        duration_seconds = EXTRACT(EPOCH FROM (NOW() - started_at))::INTEGER,
                        retry_count = :retry_count,
                        error_message = :error_message
                    WHERE id = :id
                """), {
                    "id": task_id,
                    "status": status,
                    "retry_count": retry_count,
                    "error_message": error_message
                })
                session.commit()

        except Exception as e:
            logger.error(f"Failed to log task completion: {e}")

    def log_alert(
        self,
        workflow_run_id: int,
        alert_type: str,
        component: str,
        message: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        Log workflow alert/warning.

        Args:
            workflow_run_id: Parent workflow run ID
            alert_type: 'warning', 'error', 'info'
            component: 'data_fetch', 'validation', 'feature_gen', 'model_train'
            message: Alert message
            details: Optional details dict
        """
        if workflow_run_id < 0:
            return

        try:
            # Convert details to JSON
            details_json = json.dumps(details, default=str) if details else None

            with db.get_session() as session:
                session.execute(text("""
                    INSERT INTO monitoring.workflow_alerts
                        (workflow_run_id, alert_type, component, message, details, created_at)
                    VALUES
                        (:workflow_run_id, :alert_type, :component, :message, :details::jsonb, NOW())
                """), {
                    "workflow_run_id": workflow_run_id,
                    "alert_type": alert_type,
                    "component": component,
                    "message": message,
                    "details": details_json
                })
                session.commit()

            # Also log to Prefect logger
            log_method = {
                'error': self.prefect_logger.error,
                'warning': self.prefect_logger.warning,
                'info': self.prefect_logger.info
            }.get(alert_type, self.prefect_logger.info)

            log_method(f"[{component}] {message}")

        except Exception as e:
            logger.error(f"Failed to log alert: {e}")

    @contextmanager
    def task_context(
        self,
        workflow_run_id: int,
        task_name: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Context manager for task logging with automatic completion.

        Usage:
            with logger.task_context(workflow_run_id, "fetch_data") as task_id:
                # Task logic here
                pass

        Args:
            workflow_run_id: Parent workflow run ID
            task_name: Name of the task
            metadata: Optional metadata dict

        Yields:
            task_id for the running task
        """
        task_id = self.log_task_start(workflow_run_id, task_name, metadata)

        try:
            yield task_id
            self.log_task_complete(task_id, "completed")

        except Exception as e:
            self.log_task_complete(task_id, "failed", error_message=str(e))
            raise

    def _get_flow_run_id(self) -> str:
        """
        Get Prefect flow run ID if available.

        Returns:
            Flow run ID or generated fallback ID
        """
        try:
            from prefect.context import FlowRunContext
            flow_ctx = FlowRunContext.get()
            if flow_ctx and flow_ctx.flow_run:
                return str(flow_ctx.flow_run.id)
        except Exception:
            pass

        # Fallback: generate ID from timestamp
        return f"manual_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    def _get_task_run_id(self) -> Optional[str]:
        """
        Get Prefect task run ID if available.

        Returns:
            Task run ID or None
        """
        try:
            from prefect.context import TaskRunContext
            task_ctx = TaskRunContext.get()
            if task_ctx and task_ctx.task_run:
                return str(task_ctx.task_run.id)
        except Exception:
            pass

        return None
