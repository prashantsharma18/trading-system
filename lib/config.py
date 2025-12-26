"""
Configuration management for the trading system.
Loads settings from environment variables and config files.
"""

import os
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")

    # Database
    database_url: str = Field(..., env="DATABASE_URL")
    db_pool_size: int = Field(default=20, env="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=10, env="DB_MAX_OVERFLOW")

    # Redis
    redis_url: str = Field(..., env="REDIS_URL")
    redis_ttl: int = Field(default=3600, env="REDIS_TTL")  # 1 hour default

    # Broker API
    broker_api_key: Optional[str] = Field(default=None, env="BROKER_API_KEY")
    broker_api_secret: Optional[str] = Field(default=None, env="BROKER_API_SECRET")
    broker_access_token: Optional[str] = Field(default=None, env="BROKER_ACCESS_TOKEN")

    # Strategy Configuration
    initial_capital: float = Field(default=2000000, env="INITIAL_CAPITAL")
    max_positions: int = Field(default=40, env="MAX_POSITIONS")
    rebalance_frequency: str = Field(default="weekly", env="REBALANCE_FREQUENCY")

    # Risk Management
    max_position_size_pct: float = Field(default=10.0, env="MAX_POSITION_SIZE_PCT")
    max_sector_exposure_pct: float = Field(default=30.0, env="MAX_SECTOR_EXPOSURE_PCT")
    max_drawdown_pct: float = Field(default=12.0, env="MAX_DRAWDOWN_PCT")
    daily_loss_limit_pct: float = Field(default=1.5, env="DAILY_LOSS_LIMIT_PCT")

    # Feature Flags
    enable_paper_trading: bool = Field(default=True, env="ENABLE_PAPER_TRADING")
    enable_live_trading: bool = Field(default=False, env="ENABLE_LIVE_TRADING")
    enable_v2_strategies: bool = Field(default=False, env="ENABLE_V2_STRATEGIES")
    enable_rl_portfolio: bool = Field(default=False, env="ENABLE_RL_PORTFOLIO")

    # MLflow
    mlflow_tracking_uri: str = Field(default="http://mlflow:5000", env="MLFLOW_TRACKING_URI")
    mlflow_experiment_name: str = Field(default="trading_system", env="MLFLOW_EXPERIMENT_NAME")

    # Data Sources
    nse_bhav_copy_url: str = Field(
        default="https://www.nseindia.com/api/reports",
        env="NSE_BHAV_COPY_URL"
    )
    yahoo_finance_enabled: bool = Field(default=True, env="YAHOO_FINANCE_ENABLED")

    # Monitoring
    alert_email: Optional[str] = Field(default=None, env="ALERT_EMAIL")
    slack_webhook_url: Optional[str] = Field(default=None, env="SLACK_WEBHOOK_URL")

    # Data Retention
    raw_data_retention_days: int = Field(default=3650, env="RAW_DATA_RETENTION_DAYS")
    processed_data_retention_days: int = Field(default=1825, env="PROCESSED_DATA_RETENTION_DAYS")
    log_retention_days: int = Field(default=90, env="LOG_RETENTION_DAYS")

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses lru_cache to ensure settings are loaded only once.
    """
    return Settings()


# Strategy-specific configuration
class StrategyConfig:
    """Configuration for individual strategies"""

    # V1 Strategies
    MOMENTUM_LOOKBACK_DAYS = 120  # 6 months
    MOMENTUM_REBALANCE_DAYS = 30  # Monthly

    STAT_ARB_NUM_FACTORS = 5
    STAT_ARB_SIGMA_THRESHOLD = 2.0
    STAT_ARB_HOLD_DAYS = 15

    EARNINGS_SURPRISE_MIN_BEAT_PCT = 5.0
    EARNINGS_SURPRISE_HOLD_DAYS = 25

    MULTI_FACTOR_WEIGHTS = {
        "quality": 0.33,
        "value": 0.33,
        "momentum": 0.34
    }

    # GBDT Model
    GBDT_HORIZONS = [5, 30, 60]  # Predict 5-day, 30-day, 60-day returns
    GBDT_N_ESTIMATORS = 500
    GBDT_LEARNING_RATE = 0.05
    GBDT_MAX_DEPTH = 8
    GBDT_NUM_LEAVES = 64
    GBDT_FEATURE_FRACTION = 0.8
    GBDT_BAGGING_FRACTION = 0.8
    GBDT_RETRAIN_FREQUENCY_DAYS = 90

    # V2 Enhancements
    V2_ENSEMBLE_REGIME_WEIGHTS = {
        "hsmm": 0.40,
        "dlm": 0.30,
        "clustering": 0.20,
        "garch": 0.10
    }

    V2_ABSTENTION_TRIGGERS = {
        "low_regime_confidence": 0.40,
        "fresh_regime_transition_days": 5,
        "extreme_vix_multiplier": 1.5,
        "correlation_surge_threshold": 0.85,
        "liquidity_spread_multiplier": 2.0
    }

    # RL Portfolio Optimization (PPO)
    RL_TRAINING_TIMESTEPS = 100000
    RL_LEARNING_RATE = 3e-4
    RL_GAMMA = 0.99
    RL_CLIP_RANGE = 0.2

    # Risk Management
    POSITION_LIMITS = {
        "single_stock_pct": 10.0,
        "sector_pct": 30.0,
        "strategy_pct": 40.0,
        "cash_min_pct": 5.0
    }

    DRAWDOWN_CONTROLS = {
        "level_1": {"dd_pct": -5.0, "action": "alert"},
        "level_2": {"dd_pct": -8.0, "action": "reduce_equity_30"},
        "level_3": {"dd_pct": -10.0, "action": "reduce_equity_50"},
        "level_4": {"dd_pct": -12.0, "action": "emergency_stop"}
    }

    # Asset Allocation by Regime
    REGIME_ALLOCATION = {
        "bull": {"equity": 0.75, "bonds": 0.15, "gold": 0.10},
        "bear": {"equity": 0.25, "bonds": 0.55, "gold": 0.20},
        "sideways": {"equity": 0.45, "bonds": 0.35, "gold": 0.20},
        "stagflation": {"equity": 0.25, "bonds": 0.15, "gold": 0.45, "commodities": 0.15}
    }


# Monitoring thresholds
class MonitoringConfig:
    """Configuration for monitoring and alerts"""

    METRICS_THRESHOLDS = {
        "ic_min": 0.03,
        "ic_target": 0.05,
        "sharpe_min": 1.0,
        "sharpe_target": 1.5,
        "max_drawdown_warning": -8.0,
        "max_drawdown_critical": -12.0,
        "var_95_target_pct": 2.5,
        "var_95_max_pct": 3.5,
        "portfolio_beta_min": 0.6,
        "portfolio_beta_max": 1.4,
        "data_completeness_min_pct": 95.0,
        "execution_slippage_max_pct": 0.30
    }

    ALERT_COOLDOWN_HOURS = {
        "info": 24,
        "warning": 6,
        "critical": 1
    }
