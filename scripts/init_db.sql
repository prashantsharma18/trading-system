-- Initialize TimescaleDB Extension
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Create schemas
CREATE SCHEMA IF NOT EXISTS raw_data;
CREATE SCHEMA IF NOT EXISTS features;
CREATE SCHEMA IF NOT EXISTS models;
CREATE SCHEMA IF NOT EXISTS positions;
CREATE SCHEMA IF NOT EXISTS monitoring;

-- =====================================================
-- RAW DATA SCHEMA
-- =====================================================

-- OHLCV Data (Daily stock prices)
CREATE TABLE IF NOT EXISTS raw_data.ohlcv (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    open NUMERIC(12, 2),
    high NUMERIC(12, 2),
    low NUMERIC(12, 2),
    close NUMERIC(12, 2),
    volume BIGINT,
    delivery_volume BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (time, symbol)
);

SELECT create_hypertable('raw_data.ohlcv', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_ohlcv_symbol ON raw_data.ohlcv (symbol, time DESC);

-- Fundamentals (Quarterly)
CREATE TABLE IF NOT EXISTS raw_data.fundamentals (
    quarter_end DATE NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    market_cap NUMERIC(15, 2),
    pe_ratio NUMERIC(8, 2),
    pb_ratio NUMERIC(8, 2),
    debt_to_equity NUMERIC(8, 2),
    roe NUMERIC(8, 2),
    eps NUMERIC(10, 2),
    revenue NUMERIC(15, 2),
    net_profit NUMERIC(15, 2),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (quarter_end, symbol)
);

-- Corporate Actions
CREATE TABLE IF NOT EXISTS raw_data.corporate_actions (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    action_date DATE NOT NULL,
    action_type VARCHAR(50) NOT NULL, -- split, bonus, dividend, rights
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_corporate_actions_symbol ON raw_data.corporate_actions (symbol, action_date);

-- Earnings Announcements
CREATE TABLE IF NOT EXISTS raw_data.earnings (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    announcement_date TIMESTAMPTZ NOT NULL,
    quarter_end DATE NOT NULL,
    eps_actual NUMERIC(10, 2),
    eps_consensus NUMERIC(10, 2),
    revenue_actual NUMERIC(15, 2),
    revenue_consensus NUMERIC(15, 2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_earnings_symbol ON raw_data.earnings (symbol, announcement_date DESC);

-- Analyst Estimates
CREATE TABLE IF NOT EXISTS raw_data.analyst_estimates (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    estimate_date DATE NOT NULL,
    target_date DATE NOT NULL,
    eps_consensus NUMERIC(10, 2),
    revenue_consensus NUMERIC(15, 2),
    analyst_count INT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analyst_estimates_symbol ON raw_data.analyst_estimates (symbol, estimate_date DESC);

-- News & Sentiment
CREATE TABLE IF NOT EXISTS raw_data.news (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20),
    published_at TIMESTAMPTZ NOT NULL,
    title TEXT,
    content TEXT,
    source VARCHAR(100),
    url TEXT,
    sentiment_score NUMERIC(4, 3), -- -1 to 1
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_news_symbol ON raw_data.news (symbol, published_at DESC);

-- Options Chain
CREATE TABLE IF NOT EXISTS raw_data.options (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    expiry_date DATE NOT NULL,
    strike NUMERIC(10, 2) NOT NULL,
    option_type VARCHAR(2) NOT NULL, -- CE, PE
    ltp NUMERIC(10, 2),
    iv NUMERIC(8, 4), -- Implied Volatility
    oi BIGINT, -- Open Interest
    volume BIGINT,
    PRIMARY KEY (time, symbol, expiry_date, strike, option_type)
);

SELECT create_hypertable('raw_data.options', 'time', if_not_exists => TRUE);

-- Cross-Asset Data
CREATE TABLE IF NOT EXISTS raw_data.cross_asset (
    time TIMESTAMPTZ NOT NULL,
    asset VARCHAR(20) NOT NULL, -- USDINR, CRUDE, GOLD, VIX, NASDAQ
    price NUMERIC(12, 4),
    PRIMARY KEY (time, asset)
);

SELECT create_hypertable('raw_data.cross_asset', 'time', if_not_exists => TRUE);

-- =====================================================
-- FEATURES SCHEMA (Point-in-time correct)
-- =====================================================

CREATE TABLE IF NOT EXISTS features.daily_features (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    -- Price/Volume features
    returns_1d NUMERIC(8, 6),
    returns_5d NUMERIC(8, 6),
    returns_20d NUMERIC(8, 6),
    returns_60d NUMERIC(8, 6),
    volatility_20d NUMERIC(8, 6),
    volume_ratio_20d NUMERIC(8, 4),
    -- Technical indicators
    rsi_14 NUMERIC(6, 2),
    macd NUMERIC(10, 4),
    bb_position NUMERIC(6, 4), -- Position in Bollinger Bands
    atr_14 NUMERIC(10, 4),
    -- Fundamental features (latest quarterly)
    pe_ratio NUMERIC(8, 2),
    pb_ratio NUMERIC(8, 2),
    roe NUMERIC(8, 2),
    debt_to_equity NUMERIC(8, 2),
    -- Feature engineering metadata
    feature_version VARCHAR(20),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (time, symbol)
);

SELECT create_hypertable('features.daily_features', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_daily_features_symbol ON features.daily_features (symbol, time DESC);

-- =====================================================
-- MODELS SCHEMA
-- =====================================================

-- Regime States
CREATE TABLE IF NOT EXISTS models.regime_states (
    time TIMESTAMPTZ NOT NULL PRIMARY KEY,
    regime VARCHAR(20) NOT NULL, -- bull, bear, sideways, stagflation
    confidence NUMERIC(4, 3),
    model_version VARCHAR(20),
    ensemble_agreement NUMERIC(4, 3), -- V2 only
    created_at TIMESTAMPTZ DEFAULT NOW()
);

SELECT create_hypertable('models.regime_states', 'time', if_not_exists => TRUE);

-- Strategy Signals
CREATE TABLE IF NOT EXISTS models.strategy_signals (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    strategy_name VARCHAR(50) NOT NULL,
    signal_type VARCHAR(10) NOT NULL, -- BUY, SELL, HOLD
    signal_strength NUMERIC(4, 3), -- 0 to 1
    predicted_return NUMERIC(8, 6),
    confidence NUMERIC(4, 3),
    model_version VARCHAR(20),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (time, symbol, strategy_name)
);

SELECT create_hypertable('models.strategy_signals', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_signals_symbol ON models.strategy_signals (symbol, time DESC);
CREATE INDEX IF NOT EXISTS idx_signals_strategy ON models.strategy_signals (strategy_name, time DESC);

-- Model Performance
CREATE TABLE IF NOT EXISTS models.model_performance (
    time TIMESTAMPTZ NOT NULL,
    model_name VARCHAR(50) NOT NULL,
    ic NUMERIC(6, 4), -- Information Coefficient
    sharpe NUMERIC(6, 3),
    win_rate NUMERIC(4, 3),
    avg_return NUMERIC(8, 6),
    PRIMARY KEY (time, model_name)
);

SELECT create_hypertable('models.model_performance', 'time', if_not_exists => TRUE);

-- =====================================================
-- POSITIONS SCHEMA
-- =====================================================

-- Current Holdings
CREATE TABLE IF NOT EXISTS positions.holdings (
    symbol VARCHAR(20) PRIMARY KEY,
    quantity INT NOT NULL,
    avg_price NUMERIC(12, 2) NOT NULL,
    current_price NUMERIC(12, 2),
    market_value NUMERIC(15, 2),
    pnl NUMERIC(15, 2),
    pnl_pct NUMERIC(8, 4),
    entry_date DATE NOT NULL,
    strategy_name VARCHAR(50),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Order History
CREATE TABLE IF NOT EXISTS positions.orders (
    id SERIAL PRIMARY KEY,
    order_time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    order_type VARCHAR(10) NOT NULL, -- BUY, SELL
    quantity INT NOT NULL,
    price NUMERIC(12, 2),
    status VARCHAR(20) NOT NULL, -- PENDING, FILLED, CANCELLED
    broker_order_id VARCHAR(50),
    strategy_name VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_orders_symbol ON positions.orders (symbol, order_time DESC);
CREATE INDEX IF NOT EXISTS idx_orders_status ON positions.orders (status, order_time DESC);

-- Trade History
CREATE TABLE IF NOT EXISTS positions.trades (
    id SERIAL PRIMARY KEY,
    entry_time TIMESTAMPTZ NOT NULL,
    exit_time TIMESTAMPTZ,
    symbol VARCHAR(20) NOT NULL,
    quantity INT NOT NULL,
    entry_price NUMERIC(12, 2) NOT NULL,
    exit_price NUMERIC(12, 2),
    pnl NUMERIC(15, 2),
    pnl_pct NUMERIC(8, 4),
    holding_days INT,
    strategy_name VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_trades_symbol ON positions.trades (symbol, entry_time DESC);
CREATE INDEX IF NOT EXISTS idx_trades_exit ON positions.trades (exit_time DESC);

-- Portfolio Snapshots (Daily)
CREATE TABLE IF NOT EXISTS positions.portfolio_snapshots (
    time TIMESTAMPTZ NOT NULL PRIMARY KEY,
    total_value NUMERIC(15, 2) NOT NULL,
    cash NUMERIC(15, 2) NOT NULL,
    equity_value NUMERIC(15, 2),
    bond_value NUMERIC(15, 2),
    gold_value NUMERIC(15, 2),
    num_positions INT,
    daily_pnl NUMERIC(15, 2),
    daily_pnl_pct NUMERIC(8, 4),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

SELECT create_hypertable('positions.portfolio_snapshots', 'time', if_not_exists => TRUE);

-- =====================================================
-- MONITORING SCHEMA
-- =====================================================

-- System Health Metrics
CREATE TABLE IF NOT EXISTS monitoring.system_health (
    time TIMESTAMPTZ NOT NULL PRIMARY KEY,
    metric_name VARCHAR(50) NOT NULL,
    metric_value NUMERIC(12, 4),
    status VARCHAR(20), -- OK, WARNING, CRITICAL
    created_at TIMESTAMPTZ DEFAULT NOW()
);

SELECT create_hypertable('monitoring.system_health', 'time', if_not_exists => TRUE);

-- Alerts
CREATE TABLE IF NOT EXISTS monitoring.alerts (
    id SERIAL PRIMARY KEY,
    alert_time TIMESTAMPTZ NOT NULL,
    alert_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL, -- INFO, WARNING, CRITICAL
    message TEXT,
    details JSONB,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_time ON monitoring.alerts (alert_time DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_resolved ON monitoring.alerts (resolved, alert_time DESC);

-- Data Quality Checks
CREATE TABLE IF NOT EXISTS monitoring.data_quality (
    check_time TIMESTAMPTZ NOT NULL PRIMARY KEY,
    data_source VARCHAR(50) NOT NULL,
    completeness_pct NUMERIC(5, 2),
    issues_found INT,
    issues_details JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

SELECT create_hypertable('monitoring.data_quality', 'check_time', if_not_exists => TRUE);

-- =====================================================
-- UTILITY FUNCTIONS
-- =====================================================

-- Function to calculate returns
CREATE OR REPLACE FUNCTION calculate_returns(
    p_symbol VARCHAR,
    p_start_date TIMESTAMPTZ,
    p_end_date TIMESTAMPTZ
) RETURNS NUMERIC AS $$
DECLARE
    v_start_price NUMERIC;
    v_end_price NUMERIC;
BEGIN
    SELECT close INTO v_start_price
    FROM raw_data.ohlcv
    WHERE symbol = p_symbol AND time >= p_start_date
    ORDER BY time ASC LIMIT 1;

    SELECT close INTO v_end_price
    FROM raw_data.ohlcv
    WHERE symbol = p_symbol AND time <= p_end_date
    ORDER BY time DESC LIMIT 1;

    IF v_start_price IS NULL OR v_end_price IS NULL THEN
        RETURN NULL;
    END IF;

    RETURN (v_end_price - v_start_price) / v_start_price;
END;
$$ LANGUAGE plpgsql;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_ohlcv_time ON raw_data.ohlcv (time DESC);
CREATE INDEX IF NOT EXISTS idx_features_time ON features.daily_features (time DESC);
CREATE INDEX IF NOT EXISTS idx_regime_time ON models.regime_states (time DESC);

-- Enable compression on hypertables (after 7 days)
-- NOTE: Compression policies disabled for now - requires columnstore feature
-- You can enable these later in production for better storage efficiency
-- SELECT add_compression_policy('raw_data.ohlcv', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('raw_data.options', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('raw_data.cross_asset', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('features.daily_features', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('models.regime_states', INTERVAL '7 days', if_not_exists => TRUE);
-- SELECT add_compression_policy('models.strategy_signals', INTERVAL '7 days', if_not_exists => TRUE);

-- Grant permissions (assuming 'trader' user from env)
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA raw_data TO trader;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA features TO trader;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA models TO trader;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA positions TO trader;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA monitoring TO trader;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA raw_data TO trader;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA positions TO trader;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA monitoring TO trader;

-- Create read-only user for dashboards
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'trader_readonly') THEN
    CREATE USER trader_readonly WITH PASSWORD 'readonly_password';
  END IF;
END
$$;
GRANT CONNECT ON DATABASE trading_system TO trader_readonly;
GRANT USAGE ON SCHEMA raw_data, features, models, positions, monitoring TO trader_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA raw_data TO trader_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA features TO trader_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA models TO trader_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA positions TO trader_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA monitoring TO trader_readonly;

COMMENT ON SCHEMA raw_data IS 'Raw data from NSE, BSE, Yahoo Finance, etc.';
COMMENT ON SCHEMA features IS 'Engineered features (point-in-time correct)';
COMMENT ON SCHEMA models IS 'Model predictions, signals, and performance metrics';
COMMENT ON SCHEMA positions IS 'Portfolio positions, orders, and trade history';
COMMENT ON SCHEMA monitoring IS 'System health, alerts, and data quality checks';
