"""
Daily Health Check Flow.

Runs at 09:00 IST before market open to validate system health.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List

from prefect import flow, task

from lib.monitoring.workflow_logger import WorkflowLogger
from lib.database import init_database, close_database, db, text

logger = logging.getLogger(__name__)


@task(name="check-database-connection", retries=2)
def check_database_connection() -> Dict[str, Any]:
    """
    Verify database connectivity.

    Returns:
        Health check result
    """
    try:
        with db.get_session() as session:
            result = session.execute(text("SELECT 1"))
            result.fetchone()

        return {"healthy": True, "message": "Database connected"}

    except Exception as e:
        return {"healthy": False, "error": str(e)}


@task(name="check-data-freshness", retries=1)
def check_data_freshness() -> Dict[str, Any]:
    """
    Check if yesterday's data was loaded.

    Returns:
        Data freshness check result
    """
    try:
        yesterday = (datetime.now() - timedelta(days=1)).date()

        with db.get_session() as session:
            result = session.execute(text("""
                SELECT COUNT(DISTINCT symbol) as symbol_count
                FROM market_data.daily_ohlcv
                WHERE DATE(time) = :date
            """), {"date": yesterday})

            row = result.fetchone()
            symbol_count = row[0] if row else 0

            # Expect at least 50 symbols (Nifty 50 minimum)
            healthy = symbol_count >= 50

            return {
                "healthy": healthy,
                "symbol_count": symbol_count,
                "date_checked": str(yesterday),
                "message": f"Found {symbol_count} symbols for {yesterday}"
            }

    except Exception as e:
        return {"healthy": False, "error": str(e)}


@task(name="check-disk-space", retries=1)
def check_disk_space() -> Dict[str, Any]:
    """
    Check available disk space.

    Returns:
        Disk space check result
    """
    try:
        import shutil
        stat = shutil.disk_usage("/")

        free_gb = stat.free / (1024 ** 3)
        total_gb = stat.total / (1024 ** 3)
        percent_free = (free_gb / total_gb) * 100

        # Warning if less than 20% free
        healthy = percent_free > 20

        return {
            "healthy": healthy,
            "free_gb": round(free_gb, 2),
            "total_gb": round(total_gb, 2),
            "percent_free": round(percent_free, 2),
            "message": f"{free_gb:.1f}GB free ({percent_free:.1f}%)"
        }

    except Exception as e:
        return {"healthy": False, "error": str(e)}


@task(name="check-recent-workflow-failures", retries=1)
def check_recent_workflow_failures() -> Dict[str, Any]:
    """
    Check for failed workflows in last 24 hours.

    Returns:
        Workflow failure check result
    """
    try:
        yesterday = datetime.now() - timedelta(days=1)

        with db.get_session() as session:
            result = session.execute(text("""
                SELECT
                    flow_name,
                    status,
                    error_message,
                    started_at
                FROM monitoring.workflow_runs
                WHERE started_at > :since
                  AND status = 'failed'
                ORDER BY started_at DESC
                LIMIT 10
            """), {"since": yesterday})

            failures = []
            for row in result:
                failures.append({
                    "flow_name": row[0],
                    "status": row[1],
                    "error": row[2],
                    "time": row[3].isoformat()
                })

            healthy = len(failures) == 0

            return {
                "healthy": healthy,
                "failure_count": len(failures),
                "failures": failures,
                "message": f"{len(failures)} failures in last 24h"
            }

    except Exception as e:
        return {"healthy": False, "error": str(e)}


@flow(
    name="daily-health-check",
    log_prints=True,
    description="Daily system health validation"
)
def daily_health_check_flow() -> Dict[str, Any]:
    """
    Main flow for daily health checks.

    Returns:
        Health check summary
    """
    wf_logger = WorkflowLogger()

    init_database()

    workflow_run_id = wf_logger.log_flow_start(
        flow_name="daily-health-check",
        parameters={}
    )

    try:
        # Run all health checks
        db_check = check_database_connection()
        data_check = check_data_freshness()
        disk_check = check_disk_space()
        workflow_check = check_recent_workflow_failures()

        checks = {
            "database": db_check,
            "data_freshness": data_check,
            "disk_space": disk_check,
            "workflow_failures": workflow_check
        }

        # Determine overall health
        all_healthy = all(check.get("healthy", False) for check in checks.values())

        # Log warnings for failed checks
        for check_name, check_result in checks.items():
            if not check_result.get("healthy", False):
                wf_logger.log_alert(
                    workflow_run_id=workflow_run_id,
                    alert_type="warning",
                    component="validation",
                    message=f"Health check failed: {check_name}",
                    details=check_result
                )

        result = {
            "success": True,
            "overall_healthy": all_healthy,
            "checks": checks,
            "timestamp": datetime.now().isoformat()
        }

        status = "completed" if all_healthy else "warning"

        wf_logger.log_flow_complete(
            workflow_run_id=workflow_run_id,
            status=status,
            result=result
        )

        close_database()
        return result

    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)

        wf_logger.log_flow_complete(
            workflow_run_id=workflow_run_id,
            status="failed",
            error_message=str(e)
        )

        close_database()
        raise
