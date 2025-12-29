#!/bin/bash
# Database Cleanup Script for Nifty 500 Fresh Start
# Run these commands to clean existing data and prepare for fresh 2-year backfill

echo "========================================"
echo "DATABASE CLEANUP FOR NIFTY 500"
echo "========================================"
echo ""
echo "⚠️  WARNING: This will DELETE all market data!"
echo "Make sure you have backups if needed."
echo ""
read -p "Continue with cleanup? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Cleanup cancelled."
    exit 0
fi

echo ""
echo "Starting cleanup..."
echo ""

# Connect to PostgreSQL and run cleanup commands
docker exec -i trading_postgres psql -U trader -d trading_system << 'EOF'

-- ========================================
-- STEP 1: Delete Market Data
-- ========================================
\echo 'Deleting market data...'

-- OHLCV data
TRUNCATE TABLE market_data.daily_ohlcv CASCADE;
\echo '✅ Cleared daily_ohlcv table'

-- Cross-asset data
TRUNCATE TABLE market_data.cross_asset CASCADE;
\echo '✅ Cleared cross_asset table'

-- Fundamentals
TRUNCATE TABLE market_data.fundamentals CASCADE;
\echo '✅ Cleared fundamentals table'

-- News sentiment
TRUNCATE TABLE market_data.news_sentiment CASCADE;
\echo '✅ Cleared news_sentiment table'

-- Analyst recommendations
TRUNCATE TABLE market_data.analyst_recommendations CASCADE;
\echo '✅ Cleared analyst_recommendations table'

-- ========================================
-- STEP 2: Delete Symbol Registry
-- ========================================
\echo 'Deleting symbol registry...'

TRUNCATE TABLE reference.symbol_registry CASCADE;
\echo '✅ Cleared symbol_registry table'

-- ========================================
-- STEP 3: Delete Features (if any)
-- ========================================
\echo 'Deleting features...'

TRUNCATE TABLE features.technical_features CASCADE;
\echo '✅ Cleared technical_features table'

TRUNCATE TABLE features.cross_asset_features CASCADE;
\echo '✅ Cleared cross_asset_features table'

TRUNCATE TABLE features.fundamental_features CASCADE;
\echo '✅ Cleared fundamental_features table'

TRUNCATE TABLE features.sentiment_features CASCADE;
\echo '✅ Cleared sentiment_features table'

-- ========================================
-- STEP 4: Delete Predictions (if any)
-- ========================================
\echo 'Deleting predictions...'

TRUNCATE TABLE predictions.forecast_5day CASCADE;
\echo '✅ Cleared forecast_5day table'

TRUNCATE TABLE predictions.model_metadata CASCADE;
\echo '✅ Cleared model_metadata table'

-- ========================================
-- STEP 5: Clear Monitoring Logs (Optional)
-- ========================================
\echo 'Clearing monitoring logs...'

-- Keep structure, just delete data
DELETE FROM monitoring.data_ingestion_log;
\echo '✅ Cleared data_ingestion_log'

DELETE FROM monitoring.workflow_run_log;
\echo '✅ Cleared workflow_run_log'

-- ========================================
-- STEP 6: Verify Cleanup
-- ========================================
\echo ''
\echo '========================================'
\echo 'VERIFICATION'
\echo '========================================'

-- Check row counts
SELECT
    'daily_ohlcv' as table_name,
    COUNT(*) as row_count
FROM market_data.daily_ohlcv
UNION ALL
SELECT
    'cross_asset' as table_name,
    COUNT(*) as row_count
FROM market_data.cross_asset
UNION ALL
SELECT
    'fundamentals' as table_name,
    COUNT(*) as row_count
FROM market_data.fundamentals
UNION ALL
SELECT
    'news_sentiment' as table_name,
    COUNT(*) as row_count
FROM market_data.news_sentiment
UNION ALL
SELECT
    'symbol_registry' as table_name,
    COUNT(*) as row_count
FROM reference.symbol_registry
UNION ALL
SELECT
    'technical_features' as table_name,
    COUNT(*) as row_count
FROM features.technical_features;

\echo ''
\echo '✅ All tables should show 0 rows'
\echo ''

-- ========================================
-- STEP 7: Vacuum to reclaim space
-- ========================================
\echo 'Vacuuming tables to reclaim space...'

VACUUM FULL market_data.daily_ohlcv;
VACUUM FULL market_data.cross_asset;
VACUUM FULL market_data.fundamentals;
VACUUM FULL market_data.news_sentiment;
VACUUM FULL reference.symbol_registry;

\echo '✅ Vacuum complete'

\echo ''
\echo '========================================'
\echo '✅ DATABASE CLEANUP COMPLETE'
\echo '========================================'
\echo ''
\echo 'Next steps:'
\echo '1. Run the Nifty 500 backfill script'
\echo '2. Wait for 2 years of data to load (~1-2 hours)'
\echo '3. Proceed with model training'
\echo ''

EOF

echo ""
echo "Cleanup script execution finished."
echo ""
