-- Migration 006: Create Symbol Registry Tables
-- Purpose: Store stock universe configuration, index membership, and categorization
-- Date: 2025-12-27

-- =============================================================================
-- 1. Symbol Registry Table
-- =============================================================================
-- Central registry of all symbols traded/monitored by the system

CREATE TABLE IF NOT EXISTS market_data.symbols (
    symbol VARCHAR(20) PRIMARY KEY,
    company_name VARCHAR(200),
    instrument_type VARCHAR(20) DEFAULT 'equity',  -- 'equity', 'index', 'etf'
    exchange VARCHAR(10) DEFAULT 'NSE',
    is_active BOOLEAN DEFAULT TRUE,
    market_cap_tier VARCHAR(20),  -- 'large_cap', 'mid_cap', 'small_cap'
    sector VARCHAR(50),
    industry VARCHAR(100),
    isin VARCHAR(12),
    series VARCHAR(10),  -- 'EQ', 'BE', etc.
    listing_date DATE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_symbols_sector ON market_data.symbols(sector);
CREATE INDEX IF NOT EXISTS idx_symbols_market_cap ON market_data.symbols(market_cap_tier);
CREATE INDEX IF NOT EXISTS idx_symbols_active ON market_data.symbols(is_active);
CREATE INDEX IF NOT EXISTS idx_symbols_exchange ON market_data.symbols(exchange);

COMMENT ON TABLE market_data.symbols IS 'Central registry of all stock symbols';
COMMENT ON COLUMN market_data.symbols.symbol IS 'NSE symbol (e.g., RELIANCE, TCS)';
COMMENT ON COLUMN market_data.symbols.market_cap_tier IS 'Market capitalization tier: large_cap, mid_cap, or small_cap';
COMMENT ON COLUMN market_data.symbols.is_active IS 'Whether the symbol is actively traded';

-- =============================================================================
-- 2. Index Membership Table
-- =============================================================================
-- Tracks which symbols belong to which indices (Nifty 50, Bank Nifty, etc.)

CREATE TABLE IF NOT EXISTS market_data.index_members (
    index_name VARCHAR(50) NOT NULL,  -- 'NIFTY50', 'NIFTY_BANK', etc.
    symbol VARCHAR(20) NOT NULL,
    weight DECIMAL(5, 2),              -- Percentage weight in index
    rank_in_index INT,                 -- Rank within index by weight
    member_since DATE,
    removed_date DATE,                 -- NULL if still active member
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (index_name, symbol),
    FOREIGN KEY (symbol) REFERENCES market_data.symbols(symbol) ON DELETE CASCADE
);

-- Index for active membership queries
CREATE INDEX IF NOT EXISTS idx_index_members_active
    ON market_data.index_members(index_name, symbol)
    WHERE removed_date IS NULL;

CREATE INDEX IF NOT EXISTS idx_index_members_by_index
    ON market_data.index_members(index_name, rank_in_index);

COMMENT ON TABLE market_data.index_members IS 'Tracks index membership for all NSE indices';
COMMENT ON COLUMN market_data.index_members.index_name IS 'Index identifier (e.g., NIFTY50, NIFTY_BANK)';
COMMENT ON COLUMN market_data.index_members.weight IS 'Percentage weight of stock in index';
COMMENT ON COLUMN market_data.index_members.removed_date IS 'Date when stock was removed from index (NULL if still member)';

-- =============================================================================
-- 3. Stock Categories Table
-- =============================================================================
-- Categorize stocks by sector, theme, or quality (e.g., dividend payers, growth stocks)

CREATE TABLE IF NOT EXISTS market_data.stock_categories (
    symbol VARCHAR(20) NOT NULL,
    category_name VARCHAR(50) NOT NULL,  -- 'banking', 'it', 'pharma', 'high_dividend', etc.
    category_type VARCHAR(20),           -- 'sector', 'theme', 'quality'
    rank_in_category INT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (symbol, category_name),
    FOREIGN KEY (symbol) REFERENCES market_data.symbols(symbol) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_stock_categories_name
    ON market_data.stock_categories(category_name);

CREATE INDEX IF NOT EXISTS idx_stock_categories_type
    ON market_data.stock_categories(category_type);

COMMENT ON TABLE market_data.stock_categories IS 'Categorization of stocks by sector, theme, or quality';
COMMENT ON COLUMN market_data.stock_categories.category_name IS 'Category identifier (e.g., banking, it, high_dividend)';
COMMENT ON COLUMN market_data.stock_categories.category_type IS 'Type of category: sector, theme, or quality';

-- =============================================================================
-- 4. Create updated_at trigger function (if not exists)
-- =============================================================================

CREATE OR REPLACE FUNCTION market_data.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to symbols table
DROP TRIGGER IF EXISTS update_symbols_updated_at ON market_data.symbols;
CREATE TRIGGER update_symbols_updated_at
    BEFORE UPDATE ON market_data.symbols
    FOR EACH ROW
    EXECUTE FUNCTION market_data.update_updated_at_column();

-- Apply trigger to index_members table
DROP TRIGGER IF EXISTS update_index_members_updated_at ON market_data.index_members;
CREATE TRIGGER update_index_members_updated_at
    BEFORE UPDATE ON market_data.index_members
    FOR EACH ROW
    EXECUTE FUNCTION market_data.update_updated_at_column();

-- =============================================================================
-- Migration Complete
-- =============================================================================

-- Print success message
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 006 complete: Symbol registry tables created';
    RAISE NOTICE '   - market_data.symbols';
    RAISE NOTICE '   - market_data.index_members';
    RAISE NOTICE '   - market_data.stock_categories';
END $$;
