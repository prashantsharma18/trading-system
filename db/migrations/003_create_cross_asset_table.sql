-- Migration: Create cross-asset data table
-- Description: Store cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)
-- Date: 2024-12-27

-- Create cross_asset table
CREATE TABLE IF NOT EXISTS market_data.cross_asset (
    asset VARCHAR(20) NOT NULL,
    time TIMESTAMPTZ NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    volume BIGINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Composite primary key for TimescaleDB compatibility
    PRIMARY KEY (asset, time)
);

-- Create index on time for efficient queries
CREATE INDEX IF NOT EXISTS idx_cross_asset_time ON market_data.cross_asset (time DESC);

-- Create index on asset for filtering
CREATE INDEX IF NOT EXISTS idx_cross_asset_asset ON market_data.cross_asset (asset);

-- Convert to hypertable (partitioned by time)
SELECT create_hypertable(
    'market_data.cross_asset',
    'time',
    if_not_exists => TRUE,
    chunk_time_interval => INTERVAL '1 month'
);

-- Add table comment
COMMENT ON TABLE market_data.cross_asset IS 'Cross-asset market data (indices, currencies, commodities, volatility)';
COMMENT ON COLUMN market_data.cross_asset.asset IS 'Asset identifier (NIFTY50, USDINR, INDIAVIX, GOLD, CRUDE, SPX)';
COMMENT ON COLUMN market_data.cross_asset.price IS 'Closing price or index level';
COMMENT ON COLUMN market_data.cross_asset.volume IS 'Trading volume (may be null for some assets)';
