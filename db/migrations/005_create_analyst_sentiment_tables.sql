-- Migration: Create analyst and sentiment data tables
-- Description: Store analyst ratings/estimates and news sentiment
-- Date: 2024-12-27

-- Create analyst_data table
CREATE TABLE IF NOT EXISTS market_data.analyst_data (
    symbol VARCHAR(20) NOT NULL,
    as_of_date DATE NOT NULL,

    -- Recommendations
    buy_count INTEGER,
    hold_count INTEGER,
    sell_count INTEGER,

    -- Target price
    target_price_avg DOUBLE PRECISION,
    target_price_high DOUBLE PRECISION,
    target_price_low DOUBLE PRECISION,

    -- Estimates
    eps_estimate_current_year DOUBLE PRECISION,
    eps_estimate_next_year DOUBLE PRECISION,
    revenue_estimate_current_year DOUBLE PRECISION,

    -- Recent activity
    upgrades_last_month INTEGER,
    downgrades_last_month INTEGER,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (symbol, as_of_date)
);

-- Create news_sentiment table
CREATE TABLE IF NOT EXISTS market_data.news_sentiment (
    symbol VARCHAR(20) NOT NULL,
    date DATE NOT NULL,
    headline TEXT NOT NULL,
    sentiment_score DOUBLE PRECISION NOT NULL,  -- -1 to +1
    source VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (symbol, date, headline)
);

-- Indexes for analyst_data
CREATE INDEX IF NOT EXISTS idx_analyst_date ON market_data.analyst_data (as_of_date DESC);
CREATE INDEX IF NOT EXISTS idx_analyst_symbol ON market_data.analyst_data (symbol);

-- Indexes for news_sentiment
CREATE INDEX IF NOT EXISTS idx_sentiment_date ON market_data.news_sentiment (date DESC);
CREATE INDEX IF NOT EXISTS idx_sentiment_symbol ON market_data.news_sentiment (symbol);
CREATE INDEX IF NOT EXISTS idx_sentiment_score ON market_data.news_sentiment (sentiment_score);

-- Comments
COMMENT ON TABLE market_data.analyst_data IS 'Analyst recommendations, target prices, and earnings estimates';
COMMENT ON TABLE market_data.news_sentiment IS 'News headlines with sentiment scores for stocks';

COMMENT ON COLUMN market_data.analyst_data.buy_count IS 'Number of buy recommendations';
COMMENT ON COLUMN market_data.analyst_data.target_price_avg IS 'Average analyst target price';
COMMENT ON COLUMN market_data.news_sentiment.sentiment_score IS 'Sentiment score from -1 (negative) to +1 (positive)';
