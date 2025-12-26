"""
Prefect workflow for daily data ingestion.

This workflow orchestrates the daily data pipeline:
1. Fetch NSE Bhav Copy (OHLCV data)
2. Fetch Yahoo Finance data (cross-asset)
3. Validate data quality
4. Log results to monitoring
"""

import logging
from datetime import datetime, timedelta

from prefect import flow, task
from prefect.task_runners import ConcurrentTaskRunner

from lib.config import get_settings
from lib.data.nse_ingestion import NSEBhavCopyIngestion
from lib.data.yahoo_ingestion import YahooFinanceIngestion
from lib.database import init_database

logger = logging.getLogger(__name__)
settings = get_settings()


@task(name="ingest_nse_bhav_copy", retries=3, retry_delay_seconds=60)
def ingest_nse_data(start_date: datetime, end_date: datetime) -> dict:
    """
    Ingest NSE Bhav Copy data.

    Args:
        start_date: Start date for ingestion
        end_date: End date for ingestion

    Returns:
        Dictionary with ingestion results
    """
    logger.info(f"Starting NSE ingestion for {start_date.date()} to {end_date.date()}")

    ingestion = NSEBhavCopyIngestion()
    result = ingestion.ingest(start_date, end_date)
    ingestion.log_ingestion_result(result)

    return {
        "source": result.source,
        "success": result.success,
        "rows_ingested": result.rows_ingested,
        "rows_failed": result.rows_failed,
        "duration_seconds": result.duration_seconds,
        "error_message": result.error_message
    }


@task(name="ingest_yahoo_finance", retries=3, retry_delay_seconds=60)
def ingest_yahoo_data(start_date: datetime, end_date: datetime) -> dict:
    """
    Ingest Yahoo Finance cross-asset data.

    Args:
        start_date: Start date for ingestion
        end_date: End date for ingestion

    Returns:
        Dictionary with ingestion results
    """
    logger.info(f"Starting Yahoo Finance ingestion for {start_date.date()} to {end_date.date()}")

    ingestion = YahooFinanceIngestion()
    result = ingestion.ingest(start_date, end_date)
    ingestion.log_ingestion_result(result)

    return {
        "source": result.source,
        "success": result.success,
        "rows_ingested": result.rows_ingested,
        "rows_failed": result.rows_failed,
        "duration_seconds": result.duration_seconds,
        "error_message": result.error_message
    }


@flow(
    name="daily_data_ingestion",
    task_runner=ConcurrentTaskRunner(),
    description="Daily data ingestion workflow for NSE and cross-asset data"
)
def daily_ingestion_flow(
    start_date: datetime | None = None,
    end_date: datetime | None = None
) -> dict:
    """
    Main daily ingestion workflow.

    Runs NSE and Yahoo Finance ingestion in parallel.

    Args:
        start_date: Start date (defaults to yesterday)
        end_date: End date (defaults to yesterday)

    Returns:
        Dictionary with aggregated results
    """
    # Initialize database connection
    init_database()

    # Default to yesterday's data
    if start_date is None:
        start_date = datetime.now() - timedelta(days=1)
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

    if end_date is None:
        end_date = start_date

    logger.info(f"Starting daily ingestion workflow for {start_date.date()} to {end_date.date()}")

    # Run ingestions in parallel
    nse_future = ingest_nse_data.submit(start_date, end_date)
    yahoo_future = ingest_yahoo_data.submit(start_date, end_date)

    # Wait for both to complete
    nse_result = nse_future.result()
    yahoo_result = yahoo_future.result()

    # Aggregate results
    total_rows = nse_result["rows_ingested"] + yahoo_result["rows_ingested"]
    total_failed = nse_result["rows_failed"] + yahoo_result["rows_failed"]
    all_success = nse_result["success"] and yahoo_result["success"]

    summary = {
        "workflow": "daily_data_ingestion",
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_rows_ingested": total_rows,
        "total_rows_failed": total_failed,
        "success": all_success,
        "sources": {
            "nse": nse_result,
            "yahoo": yahoo_result
        }
    }

    logger.info(f"Daily ingestion complete: {total_rows} rows ingested, success={all_success}")

    return summary


@flow(
    name="backfill_data",
    task_runner=ConcurrentTaskRunner(),
    description="Backfill historical data for a date range"
)
def backfill_flow(
    start_date: datetime,
    end_date: datetime,
    chunk_days: int = 30
) -> dict:
    """
    Backfill historical data in chunks.

    Args:
        start_date: Start date for backfill
        end_date: End date for backfill
        chunk_days: Number of days to fetch per chunk (default: 30)

    Returns:
        Dictionary with aggregated results
    """
    # Initialize database connection
    init_database()

    logger.info(f"Starting backfill from {start_date.date()} to {end_date.date()}")

    all_results = []
    current_start = start_date

    while current_start <= end_date:
        current_end = min(current_start + timedelta(days=chunk_days - 1), end_date)

        logger.info(f"Backfilling chunk: {current_start.date()} to {current_end.date()}")

        # Run daily flow for this chunk
        result = daily_ingestion_flow(current_start, current_end)
        all_results.append(result)

        current_start = current_end + timedelta(days=1)

    # Aggregate all results
    total_rows = sum(r["total_rows_ingested"] for r in all_results)
    total_failed = sum(r["total_rows_failed"] for r in all_results)
    all_success = all(r["success"] for r in all_results)

    summary = {
        "workflow": "backfill_data",
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "chunks_processed": len(all_results),
        "total_rows_ingested": total_rows,
        "total_rows_failed": total_failed,
        "success": all_success
    }

    logger.info(
        f"Backfill complete: {len(all_results)} chunks, "
        f"{total_rows} total rows, success={all_success}"
    )

    return summary


if __name__ == "__main__":
    # Example: Run daily ingestion for yesterday
    result = daily_ingestion_flow()
    print(result)
