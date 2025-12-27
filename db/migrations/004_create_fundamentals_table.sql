-- Migration: Create fundamentals data table
-- Description: Store fundamental financial data (P/E, ROE, Debt/Equity, etc.)
-- Date: 2024-12-27

-- Create fundamentals table
CREATE TABLE IF NOT EXISTS market_data.fundamentals (
    symbol VARCHAR(20) NOT NULL,
    as_of_date DATE NOT NULL,

    -- Valuation metrics
    market_cap DOUBLE PRECISION,
    pe_ratio DOUBLE PRECISION,
    pb_ratio DOUBLE PRECISION,
    ev_ebitda DOUBLE PRECISION,
    div_yield DOUBLE PRECISION,

    -- Profitability metrics
    roe DOUBLE PRECISION,              -- Return on Equity (%)
    roa DOUBLE PRECISION,              -- Return on Assets (%)
    roce DOUBLE PRECISION,             -- Return on Capital Employed (%)
    npm DOUBLE PRECISION,              -- Net Profit Margin (%)

    -- Growth metrics (YoY %)
    sales_growth DOUBLE PRECISION,
    profit_growth DOUBLE PRECISION,

    -- Quality metrics
    debt_to_equity DOUBLE PRECISION,
    current_ratio DOUBLE PRECISION,
    interest_coverage DOUBLE PRECISION,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Primary key
    PRIMARY KEY (symbol, as_of_date)
);

-- Create index on as_of_date for time-based queries
CREATE INDEX IF NOT EXISTS idx_fundamentals_date ON market_data.fundamentals (as_of_date DESC);

-- Create index on symbol
CREATE INDEX IF NOT EXISTS idx_fundamentals_symbol ON market_data.fundamentals (symbol);

-- Add table comment
COMMENT ON TABLE market_data.fundamentals IS 'Fundamental financial data for stocks (valuation, profitability, growth, quality)';
COMMENT ON COLUMN market_data.fundamentals.market_cap IS 'Market capitalization';
COMMENT ON COLUMN market_data.fundamentals.pe_ratio IS 'Price to Earnings ratio';
COMMENT ON COLUMN market_data.fundamentals.pb_ratio IS 'Price to Book ratio';
COMMENT ON COLUMN market_data.fundamentals.roe IS 'Return on Equity (%)';
COMMENT ON COLUMN market_data.fundamentals.debt_to_equity IS 'Debt to Equity ratio';
