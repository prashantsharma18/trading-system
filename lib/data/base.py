"""
Base classes for data ingestion.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

import polars as pl

logger = logging.getLogger(__name__)


class DataSourceType(Enum):
    """Types of data sources"""
    NSE_BHAV_COPY = "nse_bhav_copy"
    YAHOO_FINANCE = "yahoo_finance"
    NSE_OPTIONS = "nse_options"
    FUNDAMENTALS = "fundamentals"
    NEWS = "news"


@dataclass
class IngestionResult:
    """Result of a data ingestion operation"""
    source: str
    success: bool
    rows_ingested: int
    rows_failed: int
    start_time: datetime
    end_time: datetime
    error_message: Optional[str] = None

    @property
    def duration_seconds(self) -> float:
        """Calculate duration in seconds"""
        return (self.end_time - self.start_time).total_seconds()

    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage"""
        total = self.rows_ingested + self.rows_failed
        if total == 0:
            return 0.0
        return (self.rows_ingested / total) * 100


class DataSource(ABC):
    """
    Abstract base class for data sources.

    All data ingestion modules must inherit from this class
    and implement the required methods.
    """

    def __init__(self, source_name: str):
        self.source_name = source_name
        self.logger = logging.getLogger(f"{__name__}.{source_name}")

    @abstractmethod
    def fetch_data(self, start_date: datetime, end_date: datetime) -> pl.DataFrame:
        """
        Fetch data from the source for the given date range.

        Args:
            start_date: Start date for data fetch
            end_date: End date for data fetch

        Returns:
            Polars DataFrame with fetched data
        """
        pass

    @abstractmethod
    def validate_data(self, df: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
        """
        Validate fetched data for quality and completeness.

        Args:
            df: DataFrame to validate

        Returns:
            Tuple of (validated_df, list_of_issues)
        """
        pass

    @abstractmethod
    def transform_data(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Transform data to match database schema.

        Args:
            df: DataFrame to transform

        Returns:
            Transformed DataFrame ready for database insertion
        """
        pass

    def ingest(self, start_date: datetime, end_date: datetime) -> IngestionResult:
        """
        Main ingestion workflow: fetch -> validate -> transform -> load

        Args:
            start_date: Start date for ingestion
            end_date: End date for ingestion

        Returns:
            IngestionResult with ingestion statistics
        """
        ingestion_start = datetime.now()
        rows_ingested = 0
        rows_failed = 0
        error_message = None

        try:
            self.logger.info(
                f"Starting ingestion for {self.source_name} "
                f"from {start_date.date()} to {end_date.date()}"
            )

            # Step 1: Fetch data
            self.logger.debug("Fetching data...")
            df = self.fetch_data(start_date, end_date)

            if df.is_empty():
                self.logger.warning(f"No data fetched for {self.source_name}")
                return IngestionResult(
                    source=self.source_name,
                    success=True,
                    rows_ingested=0,
                    rows_failed=0,
                    start_time=ingestion_start,
                    end_time=datetime.now(),
                    error_message="No data available for the given date range"
                )

            self.logger.info(f"Fetched {len(df)} rows")

            # Step 2: Validate data
            self.logger.debug("Validating data...")
            validated_df, issues = self.validate_data(df)

            if issues:
                self.logger.warning(f"Data quality issues found: {issues}")

            rows_failed = len(df) - len(validated_df)

            # Step 3: Transform data
            self.logger.debug("Transforming data...")
            transformed_df = self.transform_data(validated_df)

            # Step 4: Load data
            self.logger.debug("Loading data to database...")
            rows_ingested = self._load_to_database(transformed_df)

            self.logger.info(
                f"Ingestion completed: {rows_ingested} rows ingested, "
                f"{rows_failed} rows failed"
            )

            return IngestionResult(
                source=self.source_name,
                success=True,
                rows_ingested=rows_ingested,
                rows_failed=rows_failed,
                start_time=ingestion_start,
                end_time=datetime.now()
            )

        except Exception as e:
            self.logger.error(f"Ingestion failed: {str(e)}", exc_info=True)
            error_message = str(e)

            return IngestionResult(
                source=self.source_name,
                success=False,
                rows_ingested=rows_ingested,
                rows_failed=rows_failed,
                start_time=ingestion_start,
                end_time=datetime.now(),
                error_message=error_message
            )

    @abstractmethod
    def _load_to_database(self, df: pl.DataFrame) -> int:
        """
        Load transformed data to database.

        Args:
            df: Transformed DataFrame

        Returns:
            Number of rows loaded
        """
        pass

    def log_ingestion_result(self, result: IngestionResult):
        """
        Log ingestion result to monitoring.data_quality table.

        Args:
            result: IngestionResult to log
        """
        from lib.database import db, text

        try:
            with db.get_session() as session:
                query = text("""
                    INSERT INTO monitoring.data_quality (
                        check_time, data_source, completeness_pct,
                        issues_found, issues_details
                    ) VALUES (
                        :check_time, :data_source, :completeness_pct,
                        :issues_found, :issues_details
                    )
                """)

                session.execute(query, {
                    "check_time": result.end_time,
                    "data_source": self.source_name,
                    "completeness_pct": result.success_rate,
                    "issues_found": 1 if result.rows_failed > 0 else 0,  # Integer instead of boolean
                    "issues_details": result.error_message or f"{result.rows_failed} rows failed validation"
                })
                session.commit()

        except Exception as e:
            self.logger.error(f"Failed to log ingestion result: {e}")
