# Quick Start: New Features Implementation

## Issues Found & Fixed

### Issue 1: Migration Execution ✅ FIXED
**Problem:** SQLAlchemy `text()` can't handle multi-statement SQL migrations
**Solution:** Created standalone migration script using raw psycopg2

### Issue 2: Migration Files Not in Container ✅ FIXED
**Problem:** db/migrations folder not mounted in Docker container
**Solution:** Ran migrations directly via psql from host machine
**Status:** All 4 new tables created successfully

### Issue 3: Backfill Scripts Calling Missing Migrations ✅ FIXED
**Problem:** Backfill scripts tried to run migrations that don't exist in container
**Solution:** Removed migration calls from backfill scripts (tables already exist)

### Issue 4: NSE Nifty 50 List Fetch (404 Error)
**Problem:** The Nifty 50 symbol list URL returned 404
**Impact:** Equity backfill will fail
**Solution:** Use the existing data (you already have equity data from previous backfill)

---

## Step-by-Step Instructions

### Step 1: Run Migrations First
```bash
# Create the new database tables
docker exec trading_worker python scripts/setup/run_migrations.py
```

**Expected output:**
```
================================================================================
DATABASE MIGRATIONS
================================================================================
...
Running migration: 003_create_cross_asset_table.sql
✅ 003_create_cross_asset_table.sql complete

Running migration: 004_create_fundamentals_table.sql
✅ 004_create_fundamentals_table.sql complete

Running migration: 005_create_analyst_sentiment_tables.sql
✅ 005_create_analyst_sentiment_tables.sql complete

================================================================================
✅ ALL MIGRATIONS COMPLETE
================================================================================
```

---

### Step 2: Backfill Cross-Asset Data Only
```bash
# Backfill just cross-asset (Nifty, USD/INR, VIX, Gold, Crude, SPX)
docker exec trading_worker python scripts/backfill/backfill_cross_asset.py
```

**Time:** ~30 seconds
**Expected:** 700-800 data points for 6 assets × ~120 days

---

### Step 3: Backfill Fundamentals
```bash
# Backfill fundamentals for stocks in database (auto-fetches from equity_ohlcv)
docker exec trading_worker python scripts/backfill/backfill_fundamentals.py
```

**Time:** 1-2 minutes (rate limited to 1 stock/second)
**Expected:** 40-50 stocks (those available on Screener.in)

---

### Step 4: Backfill Sentiment
```bash
# Backfill news sentiment for last 30 days
docker exec trading_worker python scripts/backfill/backfill_sentiment.py
```

**Time:** 10-15 seconds
**Expected:** 20-100 news mentions (depends on recent news)

---

### Step 5: Verify Data
```bash
# Check what was loaded
docker exec trading_postgres psql -U trader -d trading_dev -c "
SELECT 'cross_asset' as table_name, asset, COUNT(*)
FROM market_data.cross_asset
GROUP BY asset
UNION ALL
SELECT 'fundamentals', symbol, 1
FROM market_data.fundamentals
LIMIT 5;
"
```

---

### Step 6: Test Feature Generation
```bash
# Test if all features work
docker exec trading_worker python scripts/tests/features/test_new_features.py
```

**Expected output:**
```
================================================================================
TEST RESULTS SUMMARY
================================================================================
Fundamentals............................... ✅ PASS
Analyst.................................... ❌ FAIL (expected - no MoneyControl mapping)
Sentiment.................................. ✅ PASS
Integrated Pipeline........................ ✅ PASS
================================================================================
Tests passed: 3/4
```

**Note:** Analyst test will fail because MoneyControl mapping is incomplete. This is expected and OK.

---

### Step 7: Retrain Model with New Features
```bash
docker exec trading_worker python scripts/production/train_models.py
```

**What to watch for:**
- Feature count should increase from ~43 to ~70-79
- Training time will be 2-3x longer
- Feature importance will show which new features matter

---

### Step 8: Generate Predictions
```bash
docker exec trading_worker python scripts/production/generate_predictions.py
```

**Expected:** Predictions now incorporate fundamentals and sentiment!

---

## Alternative: Full Unified Backfill (SKIP FOR NOW)

**Don't use this yet** - equity backfill will fail due to NSE 404:
```bash
# This will fail on equity step
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

---

## Verification Queries

### Check Cross-Asset Data
```sql
SELECT asset, COUNT(*), MIN(time), MAX(time)
FROM market_data.cross_asset
GROUP BY asset;
```

**Expected:**
```
   asset   | count |          min          |          max
-----------+-------+-----------------------+-----------------------
 NIFTY50   |  124  | 2025-06-30 03:45:00+00| 2025-12-27 03:45:00+00
 USDINR    |  130  | ...                   | ...
 INDIAVIX  |  124  | ...                   | ...
 GOLD      |  127  | ...                   | ...
 CRUDE     |  127  | ...                   | ...
 SPX       |  126  | ...                   | ...
```

### Check Fundamentals
```sql
SELECT COUNT(*),
       COUNT(CASE WHEN pe_ratio IS NOT NULL THEN 1 END) as with_pe,
       COUNT(CASE WHEN roe IS NOT NULL THEN 1 END) as with_roe
FROM market_data.fundamentals;
```

### Check Sentiment
```sql
SELECT COUNT(*),
       AVG(sentiment_score),
       MIN(date), MAX(date)
FROM market_data.news_sentiment;
```

---

## Troubleshooting

### Migration Error: "relation already exists"
**Solution:** Tables already created, skip to Step 2

### Screener.in Returns Empty Data
**Cause:** Rate limiting or changed HTML structure
**Solution:** Check logs, may need to adjust parser

### No Sentiment Data
**Cause:** No recent news mentioning symbols
**Solution:** Normal - not all stocks get news coverage daily

### Feature Test Fails
**Check:**
1. Did migrations run? `\dt market_data.*` in psql
2. Is data backfilled? Run verification queries
3. Check logs for specific errors

---

## What You'll Have After This

✅ **Cross-Asset Features (7):** Global sentiment, volatility, currency momentum
✅ **Fundamental Features (20):** P/E, ROE, quality scores
✅ **Sentiment Features (4):** News sentiment, momentum, volume
❌ **Analyst Features (0):** Skipped for now (needs MoneyControl mapping)

**Total New Features:** ~31 additional features
**Total Features:** ~74 features (up from 43)

---

## Next Steps After Successful Backfill

1. **Analyze Feature Importance**
   - Check which new features GBDT finds useful
   - Drop features with zero importance

2. **Backtest Comparison**
   - Backtest old model (43 features)
   - Backtest new model (74 features)
   - Compare Sharpe ratios

3. **Expand Analyst Coverage** (Optional)
   - Add MoneyControl symbol mappings
   - Backfill analyst data

4. **Upgrade Sentiment** (Optional)
   - Replace keyword scorer with FinBERT
   - Add more news sources

---

## Summary Commands

```bash
# Required steps (in order):
# Migrations already done ✅

# Backfill data:
docker exec trading_worker python scripts/backfill/backfill_cross_asset.py
docker exec trading_worker python scripts/backfill/backfill_fundamentals.py
docker exec trading_worker python scripts/backfill/backfill_sentiment.py

# Verify:
docker exec trading_worker python scripts/tests/features/test_new_features.py

# Retrain:
docker exec trading_worker python scripts/production/train_models.py

# Predict:
docker exec trading_worker python scripts/production/generate_predictions.py
```

Total time: **3-4 minutes**
