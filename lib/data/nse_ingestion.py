"""
NSE Bhav Copy ingestion module.

Fetches daily OHLCV data from NSE's official reports.
Source: https://www.nseindia.com/all-reports-derivatives
"""

import io
import logging
import ssl
import time
import zipfile
from datetime import datetime, timedelta
from typing import Optional

import polars as pl
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.ssl_ import create_urllib3_context
import urllib3

from lib.config import get_settings
from lib.data.base import DataSource
from lib.database import db, text

# Disable SSL warnings when verify=False is used
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)
settings = get_settings()


class SSLContextAdapter(HTTPAdapter):
    """
    Custom HTTPAdapter that uses a more permissive SSL context.
    NSE has strict SSL/TLS requirements that may not work with default settings.
    """
    def init_poolmanager(self, *args, **kwargs):
        # Create SSL context with broader compatibility
        context = create_urllib3_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        # Allow older TLS versions if needed
        context.options &= ~ssl.OP_NO_TLSv1_2
        context.options &= ~ssl.OP_NO_TLSv1_3
        kwargs['ssl_context'] = context
        return super().init_poolmanager(*args, **kwargs)


class NSEBhavCopyIngestion(DataSource):
    """
    Ingest daily OHLCV data from NSE Bhav Copy.

    NSE provides end-of-day data in CSV format (zipped).
    File format: cm{DDMMMYYYY}bhav.csv.zip
    Example: cm01JAN2024bhav.csv.zip
    """

    # Alternative URLs to try (NSE has multiple endpoints)
    BASE_URLS = [
        "https://nsearchives.nseindia.com/content/historical/EQUITIES",  # Archives server
        "https://www1.nseindia.com/content/historical/EQUITIES",  # Primary server
        "https://www.nseindia.com/content/historical/EQUITIES",  # Main website
    ]

    # NSE requires specific headers to prevent blocking
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Cache-Control": "max-age=0"
    }

    def __init__(self):
        super().__init__(source_name="nse_bhav_copy")
        self.session = requests.Session()

        # Mount custom SSL adapter
        adapter = SSLContextAdapter()
        self.session.mount('https://', adapter)

        self.session.headers.update(self.HEADERS)

        # Initialize session by visiting NSE homepage first (to get cookies)
        self._initialize_session()

    def _initialize_session(self):
        """
        Initialize session by visiting NSE homepage to get cookies.
        NSE requires valid session cookies before downloading data.
        """
        try:
            self.logger.debug("Initializing NSE session by visiting homepage")
            # Visit NSE homepage to establish cookies
            self.session.get("https://www.nseindia.com", timeout=10, verify=False)
            time.sleep(2)  # Give NSE time to set cookies
            self.logger.debug("NSE session initialized successfully")
        except Exception as e:
            self.logger.warning(f"Failed to initialize NSE session: {e}")
            # Continue anyway - might still work

    def _build_bhav_copy_urls(self, date: datetime) -> list[str]:
        """
        Build URLs for NSE Bhav Copy file from multiple endpoints.

        URL format: https://{server}/content/historical/EQUITIES/{year}/{month}/cm{DDMMMYYYY}bhav.csv.zip

        Args:
            date: Date for which to build URLs

        Returns:
            List of URLs to try (in order of preference)
        """
        year = date.strftime("%Y")
        month = date.strftime("%b").upper()  # JAN, FEB, etc.
        filename = date.strftime("cm%d%b%Y").upper() + "bhav.csv.zip"

        return [f"{base_url}/{year}/{month}/{filename}" for base_url in self.BASE_URLS]

    def _download_bhav_copy(self, date: datetime) -> Optional[bytes]:
        """
        Download Bhav Copy file for a specific date.
        Tries multiple NSE endpoints to find one that works.

        Args:
            date: Date for Bhav Copy

        Returns:
            Zip file content as bytes, or None if download failed
        """
        urls = self._build_bhav_copy_urls(date)

        for i, url in enumerate(urls):
            try:
                self.logger.debug(f"Trying URL {i+1}/{len(urls)}: {url}")

                # Add a small delay to be respectful to NSE servers
                time.sleep(1)

                # Add referer header to simulate browser navigation
                headers = {
                    "Referer": "https://www.nseindia.com/all-reports"
                }

                response = self.session.get(
                    url,
                    headers=headers,
                    timeout=30,
                    verify=False  # Disable SSL verification to avoid TLS errors
                )
                response.raise_for_status()

                self.logger.info(f"Successfully downloaded Bhav Copy for {date.date()} from endpoint {i+1}")
                return response.content

            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 404:
                    self.logger.debug(f"Endpoint {i+1}: 404 Not Found (trying next endpoint)")
                else:
                    self.logger.warning(f"Endpoint {i+1} HTTP error: {e}")
                continue

            except requests.exceptions.SSLError as e:
                self.logger.warning(f"Endpoint {i+1} SSL error: {e}")
                continue

            except Exception as e:
                self.logger.warning(f"Endpoint {i+1} error: {e}")
                continue

        # All URLs failed
        self.logger.error(f"Failed to download Bhav Copy for {date.date()} from all endpoints")
        return None

    def _extract_csv_from_zip(self, zip_content: bytes) -> Optional[str]:
        """
        Extract CSV file from zip content.

        Args:
            zip_content: Zip file content as bytes

        Returns:
            CSV content as string, or None if extraction failed
        """
        try:
            with zipfile.ZipFile(io.BytesIO(zip_content)) as zip_file:
                # Get the first CSV file in the zip
                csv_files = [f for f in zip_file.namelist() if f.endswith('.csv')]

                if not csv_files:
                    self.logger.error("No CSV file found in zip")
                    return None

                csv_filename = csv_files[0]
                csv_content = zip_file.read(csv_filename).decode('utf-8')

                return csv_content

        except Exception as e:
            self.logger.error(f"Error extracting CSV from zip: {e}")
            return None

    def fetch_data(self, start_date: datetime, end_date: datetime) -> pl.DataFrame:
        """
        Fetch NSE Bhav Copy data for date range.

        Note: NSE data is only available for trading days.
        Weekends and holidays will be skipped automatically.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Polars DataFrame with OHLCV data
        """
        all_data = []
        current_date = start_date

        while current_date <= end_date:
            # Skip weekends
            if current_date.weekday() >= 5:  # Saturday = 5, Sunday = 6
                current_date += timedelta(days=1)
                continue

            # Download Bhav Copy
            zip_content = self._download_bhav_copy(current_date)

            if zip_content:
                # Extract CSV
                csv_content = self._extract_csv_from_zip(zip_content)

                if csv_content:
                    # Parse CSV with Polars
                    df = pl.read_csv(io.StringIO(csv_content))

                    # Add date column
                    df = df.with_columns(pl.lit(current_date.date()).alias("trade_date"))

                    all_data.append(df)

            current_date += timedelta(days=1)

        if not all_data:
            self.logger.warning("No data fetched for any date in range")
            return pl.DataFrame()

        # Concatenate all dataframes
        combined_df = pl.concat(all_data)

        self.logger.info(f"Fetched {len(combined_df)} rows across {len(all_data)} trading days")

        return combined_df

    def validate_data(self, df: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
        """
        Validate NSE Bhav Copy data.

        Checks:
        - Required columns present
        - No null values in critical columns
        - OHLC relationships (High >= Low, Open/Close between High/Low)
        - Positive volume and quantity
        - Valid series (EQ only)

        Args:
            df: DataFrame to validate

        Returns:
            Tuple of (validated_df, list_of_issues)
        """
        issues = []

        # Required columns
        required_cols = ["SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE",
                        "TOTTRDQTY", "TOTTRDVAL", "trade_date"]

        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return pl.DataFrame(), issues

        # Filter to EQ series only (equity)
        original_count = len(df)
        df = df.filter(pl.col("SERIES") == "EQ")
        filtered_count = original_count - len(df)

        if filtered_count > 0:
            self.logger.info(f"Filtered out {filtered_count} non-EQ series rows")

        # Remove rows with null values in critical columns
        critical_cols = ["SYMBOL", "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY"]
        before_null_filter = len(df)

        for col in critical_cols:
            df = df.filter(pl.col(col).is_not_null())

        null_filtered = before_null_filter - len(df)
        if null_filtered > 0:
            issues.append(f"Removed {null_filtered} rows with null values")

        # Validate OHLC relationships
        invalid_ohlc = df.filter(
            (pl.col("HIGH") < pl.col("LOW")) |
            (pl.col("OPEN") > pl.col("HIGH")) |
            (pl.col("OPEN") < pl.col("LOW")) |
            (pl.col("CLOSE") > pl.col("HIGH")) |
            (pl.col("CLOSE") < pl.col("LOW"))
        )

        if len(invalid_ohlc) > 0:
            issues.append(f"Found {len(invalid_ohlc)} rows with invalid OHLC relationships")
            df = df.filter(
                (pl.col("HIGH") >= pl.col("LOW")) &
                (pl.col("OPEN") <= pl.col("HIGH")) &
                (pl.col("OPEN") >= pl.col("LOW")) &
                (pl.col("CLOSE") <= pl.col("HIGH")) &
                (pl.col("CLOSE") >= pl.col("LOW"))
            )

        # Validate positive volume
        invalid_volume = df.filter(pl.col("TOTTRDQTY") <= 0)
        if len(invalid_volume) > 0:
            issues.append(f"Found {len(invalid_volume)} rows with zero/negative volume")
            df = df.filter(pl.col("TOTTRDQTY") > 0)

        self.logger.info(f"Validation complete: {len(df)} valid rows, {len(issues)} issues found")

        return df, issues

    def transform_data(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Transform NSE data to match raw_data.ohlcv schema.

        Schema:
        - time: timestamp (using trade_date)
        - symbol: text
        - open: double precision
        - high: double precision
        - low: double precision
        - close: double precision
        - volume: bigint
        - trades: bigint (not available in NSE, will use 0)
        - vwap: double precision (calculated from TOTTRDVAL/TOTTRDQTY)

        Args:
            df: Validated DataFrame

        Returns:
            Transformed DataFrame
        """
        transformed = df.select([
            pl.col("trade_date").cast(pl.Datetime).alias("time"),
            pl.col("SYMBOL").alias("symbol"),
            pl.col("OPEN").alias("open"),
            pl.col("HIGH").alias("high"),
            pl.col("LOW").alias("low"),
            pl.col("CLOSE").alias("close"),
            pl.col("TOTTRDQTY").cast(pl.Int64).alias("volume"),
            pl.lit(0).cast(pl.Int64).alias("trades"),  # NSE doesn't provide trade count
            (pl.col("TOTTRDVAL") / pl.col("TOTTRDQTY")).alias("vwap")
        ])

        self.logger.info(f"Transformed {len(transformed)} rows")

        return transformed

    def _load_to_database(self, df: pl.DataFrame) -> int:
        """
        Load data to raw_data.ohlcv table.

        Uses INSERT ... ON CONFLICT DO UPDATE to handle duplicates.

        Args:
            df: Transformed DataFrame

        Returns:
            Number of rows loaded
        """
        if df.is_empty():
            return 0

        try:
            with db.get_session() as session:
                # Convert Polars DataFrame to list of dicts
                records = df.to_dicts()

                # Bulk insert with conflict handling
                query = text("""
                    INSERT INTO raw_data.ohlcv (
                        time, symbol, open, high, low, close, volume, trades, vwap
                    ) VALUES (
                        :time, :symbol, :open, :high, :low, :close, :volume, :trades, :vwap
                    )
                    ON CONFLICT (time, symbol)
                    DO UPDATE SET
                        open = EXCLUDED.open,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        close = EXCLUDED.close,
                        volume = EXCLUDED.volume,
                        trades = EXCLUDED.trades,
                        vwap = EXCLUDED.vwap,
                        updated_at = NOW()
                """)

                session.execute(query, records)
                session.commit()

                self.logger.info(f"Loaded {len(records)} rows to database")

                return len(records)

        except Exception as e:
            self.logger.error(f"Error loading data to database: {e}")
            raise
