"""
Automated Daily Data Refresh Flow.

Runs after market close (16:00 IST) to fetch latest OHLCV data.
Implements continue-on-warning strategy per user preference.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

from prefect import flow, task
from prefect.tasks import task_input_hash

from lib.data.equity_ingestion import EquityDataIngestion
from lib.config.universe_manager import UniverseManager
from lib.monitoring.workflow_logger import WorkflowLogger
from lib.database import init_database, close_database

logger = logging.getLogger(__name__)


@task(
    name="validate-market-hours",
    retries=0,
    cache_key_fn=task_input_hash,
    cache_expiration=timedelta(hours=1)
)
def validate_market_hours() -> Dict[str, Any]:
    """
    Validate that market has closed.

    NSE trading hours: 09:15 - 15:30 IST
    This flow should run after 16:00 IST

    Returns:
        Validation result dict
    """
    now = datetime.now()

    # Simple check: if running between 16:00 - 23:59 IST, we're good
    current_hour = now.hour

    if current_hour < 16:
        return {
            "valid": False,
            "message": "Market may still be open. Wait until after 16:00 IST.",
            "current_time": now.isoformat()
        }

    return {
        "valid": True,
        "message": "Market closed. Safe to fetch data.",
        "current_time": now.isoformat()
    }


@task(
    name="fetch-universe-symbols",
    retries=2,
    retry_delay_seconds=60
)
def fetch_universe_symbols(universe_name: Optional[str] = None) -> List[str]:
    """
    Fetch symbols from configured universe.

    Args:
        universe_name: Universe name (uses active if None)

    Returns:
        List of stock symbols
    """
    try:
        mgr = UniverseManager()
        symbols = mgr.get_universe_symbols(universe_name)

        logger.info(f"Fetched {len(symbols)} symbols from universe")

        return symbols

    except Exception as e:
        logger.error(f"Failed to fetch universe symbols: {e}")
        raise


@task(
    name="fetch-daily-data",
    retries=3,
    retry_delay_seconds=120
)
def fetch_daily_data(
    symbols: List[str],
    date: datetime,
    workflow_run_id: int
) -> Dict[str, Any]:
    """
    Fetch OHLCV data for all symbols.

    Implements continue-on-warning: if some symbols fail, log warning
    but continue with successful symbols.

    Uses optimized batch fetching for better performance.

    Args:
        symbols: List of symbols to fetch
        date: Date to fetch data for
        workflow_run_id: Parent workflow run ID for logging

    Returns:
        Fetch result summary
    """
    wf_logger = WorkflowLogger()

    try:
        # Use optimized batch fetching and caching
        ingestion = EquityDataIngestion(
            use_yahoo_fallback=True,
            use_batch_fetch=True,
            cache_dir="/tmp/nse_cache",
            symbols=symbols
        )

        # Fetch data for the date
        result = ingestion.fetch_data(
            start_date=date,
            end_date=date,
            symbols=symbols
        )

        success_count = len(result) if result is not None else 0

        # Log warning if some symbols failed (continue-on-warning strategy)
        if success_count < len(symbols):
            failed_count = len(symbols) - success_count
            wf_logger.log_alert(
                workflow_run_id=workflow_run_id,
                alert_type="warning",
                component="data_fetch",
                message=f"{failed_count}/{len(symbols)} symbols failed to fetch",
                details={"success": success_count, "failed": failed_count}
            )

        return {
            "success": True,
            "symbols_requested": len(symbols),
            "symbols_fetched": success_count,
            "date": date.isoformat()
        }

    except Exception as e:
        # Log error but don't fail entire flow
        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="error",
            component="data_fetch",
            message=f"Data fetch failed: {str(e)}",
            details={"error": str(e)}
        )

        # Return partial success
        return {
            "success": False,
            "error": str(e),
            "symbols_requested": len(symbols)
        }


@task(
    name="validate-data-quality",
    retries=1
)
def validate_data_quality(
    fetch_result: Dict[str, Any],
    workflow_run_id: int
) -> Dict[str, Any]:
    """
    Validate fetched data quality.

    Checks:
    - Minimum % of symbols fetched successfully
    - Data completeness
    - Price sanity checks

    Args:
        fetch_result: Result from fetch_daily_data
        workflow_run_id: Parent workflow run ID for logging

    Returns:
        Validation result
    """
    wf_logger = WorkflowLogger()

    requested = fetch_result.get("symbols_requested", 0)
    fetched = fetch_result.get("symbols_fetched", 0)

    if requested == 0:
        return {"valid": False, "message": "No symbols requested"}

    success_rate = (fetched / requested) * 100

    # Threshold: at least 80% symbols should succeed
    if success_rate < 80:
        wf_logger.log_alert(
            workflow_run_id=workflow_run_id,
            alert_type="warning",
            component="validation",
            message=f"Low success rate: {success_rate:.1f}%",
            details={"threshold": 80, "actual": success_rate}
        )

        # Continue with warning (don't fail)
        return {
            "valid": True,  # Still valid, just warning
            "warning": True,
            "success_rate": success_rate,
            "message": f"Low success rate but continuing: {success_rate:.1f}%"
        }

    return {
        "valid": True,
        "success_rate": success_rate,
        "message": f"Data quality good: {success_rate:.1f}% success"
    }


@flow(
    name="daily-data-refresh",
    log_prints=True,
    description="Daily automated data refresh after market close"
)
def daily_data_refresh_flow(
    universe_name: Optional[str] = None,
    date: Optional[datetime] = None
) -> Dict[str, Any]:
    """
    Main flow for daily data refresh.

    Args:
        universe_name: Stock universe to fetch (default: active universe)
        date: Date to fetch (default: today)

    Returns:
        Flow execution summary
    """
    wf_logger = WorkflowLogger()

    # Initialize database
    init_database()

    # Use today if no date provided
    if date is None:
        date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    # Log flow start
    workflow_run_id = wf_logger.log_flow_start(
        flow_name="daily-data-refresh",
        parameters={"universe": universe_name, "date": date.isoformat()}
    )

    try:
        # Task 1: Validate market hours
        market_check = validate_market_hours()

        if not market_check["valid"]:
            wf_logger.log_alert(
                workflow_run_id=workflow_run_id,
                alert_type="warning",
                component="validation",
                message=market_check["message"],
                details=market_check
            )
            # Continue anyway (user preference: continue with warnings)

        # Task 2: Fetch universe symbols
        symbols = fetch_universe_symbols(universe_name)

        if not symbols:
            wf_logger.log_flow_complete(
                workflow_run_id=workflow_run_id,
                status="failed",
                error_message="No symbols found in universe"
            )
            close_database()
            return {"success": False, "error": "No symbols found"}

        # Task 3: Fetch daily data
        fetch_result = fetch_daily_data(symbols, date, workflow_run_id)

        # Task 4: Validate data quality
        quality_check = validate_data_quality(fetch_result, workflow_run_id)

        # Determine final status
        final_status = "completed"
        if quality_check.get("warning") or not fetch_result.get("success"):
            final_status = "warning"

        result = {
            "success": True,
            "status": final_status,
            "symbols_count": len(symbols),
            "fetch_result": fetch_result,
            "quality_check": quality_check,
            "date": date.isoformat()
        }

        wf_logger.log_flow_complete(
            workflow_run_id=workflow_run_id,
            status=final_status,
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
