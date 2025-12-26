"""
Database connection and utilities.
Uses SQLAlchemy with TimescaleDB.
"""

import logging
from contextlib import contextmanager
from typing import Generator, Optional

import redis
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from lib.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# SQLAlchemy Base
Base = declarative_base()


class Database:
    """Database connection manager"""

    def __init__(self):
        self.engine: Optional[Engine] = None
        self.session_factory: Optional[sessionmaker] = None
        self._redis_client: Optional[redis.Redis] = None

    def init_db(self):
        """Initialize database connection"""
        if self.engine is not None:
            logger.warning("Database already initialized")
            return

        logger.info(f"Initializing database connection to {settings.database_url}")

        self.engine = create_engine(
            str(settings.database_url),
            poolclass=QueuePool,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_pre_ping=True,  # Verify connections before using
            echo=settings.environment == "development",
        )

        # Enable TimescaleDB-specific optimizations
        @event.listens_for(self.engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            with dbapi_conn.cursor() as cursor:
                # Set timezone to UTC
                cursor.execute("SET TIME ZONE 'UTC';")
                # Enable parallel queries
                cursor.execute("SET max_parallel_workers_per_gather = 4;")

        self.session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )

        logger.info("Database connection initialized successfully")

    def close(self):
        """Close database connection"""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connection closed")

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """
        Get a database session as a context manager.

        Usage:
            with db.get_session() as session:
                result = session.query(Model).all()
        """
        if self.session_factory is None:
            self.init_db()

        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def init_redis(self) -> redis.Redis:
        """Initialize Redis connection"""
        if self._redis_client is not None:
            return self._redis_client

        logger.info(f"Initializing Redis connection to {settings.redis_url}")

        self._redis_client = redis.from_url(
            str(settings.redis_url),
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )

        # Test connection
        try:
            self._redis_client.ping()
            logger.info("Redis connection initialized successfully")
        except redis.RedisError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self._redis_client = None
            raise

        return self._redis_client

    @property
    def redis(self) -> redis.Redis:
        """Get Redis client"""
        if self._redis_client is None:
            self.init_redis()
        return self._redis_client


# Global database instance
db = Database()


def get_db() -> Database:
    """Get the global database instance"""
    return db


def init_database():
    """Initialize database on startup"""
    db.init_db()
    db.init_redis()


def close_database():
    """Close database connections on shutdown"""
    db.close()
    if db._redis_client:
        db._redis_client.close()


# Utility functions for common queries
class DatabaseUtils:
    """Utility functions for common database operations"""

    @staticmethod
    def execute_query(query: str, params: Optional[dict] = None) -> list:
        """
        Execute a raw SQL query and return results.

        Args:
            query: SQL query string
            params: Query parameters (optional)

        Returns:
            List of result rows
        """
        with db.get_session() as session:
            result = session.execute(text(query), params or {})
            return result.fetchall()

    @staticmethod
    def execute_update(query: str, params: Optional[dict] = None) -> int:
        """
        Execute an UPDATE/INSERT/DELETE query.

        Args:
            query: SQL query string
            params: Query parameters (optional)

        Returns:
            Number of affected rows
        """
        with db.get_session() as session:
            result = session.execute(text(query), params or {})
            session.commit()
            return result.rowcount

    @staticmethod
    def get_latest_regime() -> Optional[dict]:
        """Get the most recent regime state"""
        query = """
            SELECT time, regime, confidence, ensemble_agreement
            FROM models.regime_states
            ORDER BY time DESC
            LIMIT 1
        """
        result = DatabaseUtils.execute_query(query)
        if result:
            row = result[0]
            return {
                "time": row[0],
                "regime": row[1],
                "confidence": float(row[2]) if row[2] else None,
                "ensemble_agreement": float(row[3]) if row[3] else None
            }
        return None

    @staticmethod
    def get_active_positions() -> list:
        """Get all current portfolio positions"""
        query = """
            SELECT symbol, quantity, avg_price, current_price,
                   market_value, pnl, pnl_pct, entry_date, strategy_name
            FROM positions.holdings
            WHERE quantity > 0
            ORDER BY market_value DESC
        """
        return DatabaseUtils.execute_query(query)

    @staticmethod
    def get_portfolio_value() -> Optional[float]:
        """Get latest total portfolio value"""
        query = """
            SELECT total_value
            FROM positions.portfolio_snapshots
            ORDER BY time DESC
            LIMIT 1
        """
        result = DatabaseUtils.execute_query(query)
        return float(result[0][0]) if result else None

    @staticmethod
    def get_ic_for_strategy(strategy_name: str, days: int = 30) -> list:
        """
        Get Information Coefficient history for a strategy.

        Args:
            strategy_name: Name of the strategy
            days: Number of days to look back

        Returns:
            List of (time, ic) tuples
        """
        query = """
            SELECT time, ic
            FROM models.model_performance
            WHERE model_name = :strategy
              AND time >= NOW() - INTERVAL ':days days'
            ORDER BY time DESC
        """
        return DatabaseUtils.execute_query(
            query,
            {"strategy": strategy_name, "days": days}
        )

    @staticmethod
    def check_data_quality(source: str, date: str) -> Optional[dict]:
        """Check data quality for a specific source and date"""
        query = """
            SELECT completeness_pct, issues_found, issues_details
            FROM monitoring.data_quality
            WHERE data_source = :source
              AND check_time::date = :date::date
            ORDER BY check_time DESC
            LIMIT 1
        """
        result = DatabaseUtils.execute_query(
            query,
            {"source": source, "date": date}
        )
        if result:
            row = result[0]
            return {
                "completeness_pct": float(row[0]),
                "issues_found": row[1],
                "issues_details": row[2]
            }
        return None
