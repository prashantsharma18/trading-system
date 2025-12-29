"""
Prefect flows for market data ingestion.

Flows:
1. Historical Backfill - Backfill historical data for a date range
2. Daily Update - Daily scheduled update of market data
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from prefect import flow, task
from prefect.blocks.system import Secret

from lib.data.equity_ingestion import EquityDataIngestion, backfill_historical_data, update_daily_data
from lib.data.base import IngestionResult
from lib.database import init_database, close_database
from lib.models.market_data import init_market_data_schema, DataIngestionLog
from lib.database import db
from sqlalchemy import text

logger = logging.getLogger(__name__)


@task(name="initialize-database", retries=2, retry_delay_seconds=30)
def initialize_db_task():
    """Initialize database connection and schema."""
    logger.info("Initializing database...")
    init_database()
    init_market_data_schema(db.engine)
    logger.info("✅ Database initialized")


@task(name="fetch-symbols", retries=3, retry_delay_seconds=10)
def fetch_symbols_task(symbol_list: Optional[str] = None) -> List[str]:
    """
    Fetch list of symbols to ingest.

    Args:
        symbol_list: Comma-separated symbol list or preset name (nifty50, nifty100, nifty500, all)

    Returns:
        List of symbols
    """
    from lib.data_sources.nse_data_fetcher import NSEDataFetcher

    fetcher = NSEDataFetcher()

    if symbol_list is None or symbol_list.lower() == "nifty50":
        logger.info("Fetching Nifty 50 symbols...")
        symbols = fetcher.get_nifty50_symbols()
    elif symbol_list.lower() == "nifty100":
        logger.info("Fetching Nifty 100 symbols...")
        symbols = fetcher.get_nifty100_symbols()
    elif symbol_list.lower() == "nifty500":
        logger.info("Fetching Nifty 500 symbols...")
        symbols = fetcher.get_nifty500_symbols()
    elif symbol_list.lower() == "all":
        logger.info("Fetching all equity symbols...")
        symbols = fetcher.get_all_equity_symbols()
    else:
        # Comma-separated list
        symbols = [s.strip().upper() for s in symbol_list.split(",")]
        logger.info(f"Using provided symbol list: {len(symbols)} symbols")

    if not symbols:
        raise ValueError("Failed to fetch symbols")

    logger.info(f"✅ Retrieved {len(symbols)} symbols")
    return symbols


@task(name="ingest-equity-data", retries=1, retry_delay_seconds=60)
def ingest_equity_data_task(
    start_date: datetime,
    end_date: datetime,
    symbols: List[str],
    use_yahoo_fallback: bool = True,
    use_batch_fetch: bool = True,
    cache_dir: Optional[str] = "/tmp/nse_cache"
) -> IngestionResult:
    """
    Ingest equity OHLCV data for given date range and symbols.

    Args:
        start_date: Start date for ingestion
        end_date: End date for ingestion
        symbols: List of symbols to ingest
        use_yahoo_fallback: Whether to use Yahoo Finance fallback
        use_batch_fetch: Whether to use batch fetching (much faster, recommended)
        cache_dir: Directory to cache Bhav Copies (None = no caching, default: /tmp/nse_cache)

    Returns:
        IngestionResult
    """
    logger.info(
        f"Ingesting data for {len(symbols)} symbols "
        f"from {start_date.date()} to {end_date.date()}"
    )

    ingestion = EquityDataIngestion(
        use_yahoo_fallback=use_yahoo_fallback,
        use_batch_fetch=use_batch_fetch,
        cache_dir=cache_dir,
        symbols=symbols
    )

    # Update symbols table
    ingestion.update_symbols_table(symbols)

    # Run ingestion (calls fetch -> validate -> transform -> load)
    result = ingestion.ingest(start_date, end_date)

    logger.info(
        f"Ingestion completed: {result.rows_ingested} rows ingested, "
        f"{result.rows_failed} rows failed, "
        f"duration: {result.duration_seconds:.2f}s"
    )

    return result


@task(name="log-ingestion-result")
def log_ingestion_result_task(
    result: IngestionResult,
    start_date: datetime,
    end_date: datetime,
    flow_run_id: Optional[str] = None
):
    """
    Log ingestion result to monitoring.data_ingestion_log table.

    Args:
        result: IngestionResult from ingestion task
        start_date: Start date of ingestion
        end_date: End date of ingestion
        flow_run_id: Prefect flow run ID
    """
    try:
        with db.get_session() as session:
            query = text("""
                INSERT INTO monitoring.data_ingestion_log (
                    ingestion_time, data_source, start_date, end_date,
                    rows_fetched, rows_ingested, rows_failed,
                    duration_seconds, success, error_message, flow_run_id
                ) VALUES (
                    :ingestion_time, :data_source, :start_date, :end_date,
                    :rows_fetched, :rows_ingested, :rows_failed,
                    :duration_seconds, :success, :error_message, :flow_run_id
                )
            """)

            session.execute(query, {
                "ingestion_time": result.end_time,
                "data_source": result.source,
                "start_date": start_date,
                "end_date": end_date,
                "rows_fetched": result.rows_ingested + result.rows_failed,
                "rows_ingested": result.rows_ingested,
                "rows_failed": result.rows_failed,
                "duration_seconds": result.duration_seconds,
                "success": result.success,
                "error_message": result.error_message,
                "flow_run_id": flow_run_id
            })
            session.commit()

            logger.info("✅ Logged ingestion result to database")

    except Exception as e:
        logger.error(f"Failed to log ingestion result: {e}")


@flow(name="historical-backfill", log_prints=True)
def historical_backfill_flow(
    start_date: str,
    end_date: str,
    symbol_list: Optional[str] = "nifty50",
    use_yahoo_fallback: bool = True,
    use_batch_fetch: bool = True,
    cache_dir: Optional[str] = "/tmp/nse_cache"
):
    """
    Backfill historical equity data.

    Args:
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        symbol_list: Symbol list preset or comma-separated symbols (default: nifty50)
        use_yahoo_fallback: Whether to use Yahoo Finance fallback (default: True)
        use_batch_fetch: Whether to use batch fetching (much faster, recommended, default: True)
        cache_dir: Directory to cache Bhav Copies (None = no caching, default: /tmp/nse_cache)

    Example:
        # Backfill Nifty 50 for last 6 months (with optimizations)
        historical_backfill_flow(
            start_date="2024-06-01",
            end_date="2024-12-27",
            symbol_list="nifty50"
        )

        # Backfill specific symbols
        historical_backfill_flow(
            start_date="2024-01-01",
            end_date="2024-12-27",
            symbol_list="RELIANCE,TCS,INFY,HDFCBANK"
        )
    """
    logger.info("=" * 80)
    logger.info("HISTORICAL BACKFILL FLOW")
    logger.info("=" * 80)

    # Parse dates
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    logger.info(f"Date range: {start_dt.date()} to {end_dt.date()}")
    logger.info(f"Optimizations: batch_fetch={use_batch_fetch}, caching={'enabled' if cache_dir else 'disabled'}")

    # Initialize database
    initialize_db_task()

    # Fetch symbols
    symbols = fetch_symbols_task(symbol_list=symbol_list)

    # Run ingestion
    result = ingest_equity_data_task(
        start_date=start_dt,
        end_date=end_dt,
        symbols=symbols,
        use_yahoo_fallback=use_yahoo_fallback,
        use_batch_fetch=use_batch_fetch,
        cache_dir=cache_dir
    )

    # Log result
    flow_run_id = None
    try:
        from prefect.runtime import flow_run
        flow_run_id = flow_run.id
    except:
        pass

    log_ingestion_result_task(
        result=result,
        start_date=start_dt,
        end_date=end_dt,
        flow_run_id=flow_run_id
    )

    logger.info("=" * 80)
    logger.info(f"BACKFILL COMPLETED")
    logger.info(f"Rows ingested: {result.rows_ingested}")
    logger.info(f"Rows failed: {result.rows_failed}")
    logger.info(f"Duration: {result.duration_seconds:.2f}s")
    logger.info(f"Success rate: {result.success_rate:.2f}%")
    logger.info("=" * 80)

    return result


@flow(name="daily-data-update", log_prints=True)
def daily_data_update_flow(
    date: Optional[str] = None,
    symbol_list: Optional[str] = "nifty50",
    use_yahoo_fallback: bool = True,
    use_batch_fetch: bool = True,
    cache_dir: Optional[str] = "/tmp/nse_cache"
):
    """
    Daily update of equity market data.

    Runs after market close (after 3:30 PM IST) to fetch latest data.

    Args:
        date: Date to update in YYYY-MM-DD format (default: yesterday)
        symbol_list: Symbol list preset or comma-separated symbols (default: nifty50)
        use_yahoo_fallback: Whether to use Yahoo Finance fallback (default: True)
        use_batch_fetch: Whether to use batch fetching (much faster, recommended, default: True)
        cache_dir: Directory to cache Bhav Copies (None = no caching, default: /tmp/nse_cache)

    Example:
        # Update yesterday's data for Nifty 50 (with optimizations)
        daily_data_update_flow()

        # Update specific date
        daily_data_update_flow(date="2024-12-26")

        # Update for Nifty 100
        daily_data_update_flow(symbol_list="nifty100")
    """
    logger.info("=" * 80)
    logger.info("DAILY DATA UPDATE FLOW")
    logger.info("=" * 80)

    # Parse date (default to yesterday)
    if date is None:
        update_dt = datetime.now() - timedelta(days=1)
    else:
        update_dt = datetime.strptime(date, "%Y-%m-%d")

    logger.info(f"Updating data for: {update_dt.date()}")
    logger.info(f"Optimizations: batch_fetch={use_batch_fetch}, caching={'enabled' if cache_dir else 'disabled'}")

    # Initialize database
    initialize_db_task()

    # Fetch symbols
    symbols = fetch_symbols_task(symbol_list=symbol_list)

    # Run ingestion for single day
    result = ingest_equity_data_task(
        start_date=update_dt,
        end_date=update_dt,
        symbols=symbols,
        use_yahoo_fallback=use_yahoo_fallback,
        use_batch_fetch=use_batch_fetch,
        cache_dir=cache_dir
    )

    # Log result
    flow_run_id = None
    try:
        from prefect.runtime import flow_run
        flow_run_id = flow_run.id
    except:
        pass

    log_ingestion_result_task(
        result=result,
        start_date=update_dt,
        end_date=update_dt,
        flow_run_id=flow_run_id
    )

    logger.info("=" * 80)
    logger.info(f"DAILY UPDATE COMPLETED")
    logger.info(f"Rows ingested: {result.rows_ingested}")
    logger.info(f"Rows failed: {result.rows_failed}")
    logger.info(f"Duration: {result.duration_seconds:.2f}s")
    logger.info("=" * 80)

    return result


if __name__ == "__main__":
    # Example: Run historical backfill for last 7 days
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)

    historical_backfill_flow(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        symbol_list="RELIANCE,TCS,INFY",  # Test with 3 symbols
        use_yahoo_fallback=True
    )
