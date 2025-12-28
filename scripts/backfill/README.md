# Data Backfill Scripts

Scripts for loading historical data into the trading system database.

## Overview

Backfill scripts populate the database with historical market data needed for:
- Training machine learning models
- Backtesting trading strategies
- Generating features for predictions
- Analyzing historical patterns

## Scripts

### backfill_all_data.py (RECOMMENDED)

**Purpose**: Comprehensive backfill covering all data types

**What it does**:
- Equity OHLCV (6 months from NSE + Yahoo fallback)
- Cross-asset data (Nifty 50, USD/INR, VIX, Gold, Crude, S&P 500)
- Fundamentals (P/E, ROE, profit margins, debt ratios, etc.)
- News sentiment (last 30 days from Economic Times)

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

**Duration**: ~30-60 minutes for 6 months

**Data Volume**:
- ~50-100 stocks (Nifty 50 constituents)
- ~180 trading days per stock
- 6 cross-asset indicators
- Fundamental metrics for each stock
- ~30 days of sentiment data

**Output**:
```
Equity OHLCV: 9,000+ rows
Cross-asset: 1,000+ data points
Fundamentals: 50+ stocks
Sentiment: 200+ news items
```

**Next Steps After Backfill**:
1. Generate features: `python scripts/tests/features/test_features.py`
2. Train models: `python scripts/production/train_models.py`
3. Generate predictions: `python scripts/production/generate_predictions.py`

---

### backfill_data.py

**Purpose**: Quick equity OHLCV backfill only

**What it does**:
- Fetches equity OHLCV from NSE
- Falls back to Yahoo Finance if NSE fails
- Simpler and faster than comprehensive backfill

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_data.py
```

**Duration**: ~15-20 minutes

**When to use**:
- Quick equity data refresh
- Testing data ingestion pipeline
- Don't need cross-asset/fundamentals/sentiment

**Data Volume**:
- Equity OHLCV only
- ~50-100 stocks
- ~180 days

---

### backfill_cross_asset.py

**Purpose**: Backfill macro cross-asset indicators

**What it does**:
- Nifty 50 index (market benchmark)
- USD/INR forex rate (currency risk)
- India VIX (volatility index)
- Gold prices (safe haven indicator)
- Crude oil prices (inflation indicator)
- S&P 500 index (global market sentiment)

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_cross_asset.py
```

**Duration**: ~5 minutes

**When to use**:
- Load macro indicators for feature engineering
- Update cross-asset data separately
- Feature generation requires market context

**Tables Updated**:
- `market_data.cross_asset`

---

### backfill_fundamentals.py

**Purpose**: Backfill fundamental metrics from Screener.in

**What it does**:
- P/E ratio (price-to-earnings)
- ROE (return on equity)
- ROA (return on assets)
- Debt-to-equity ratio
- Profit margins (gross, operating, net)
- Earnings growth rates
- Book value
- Sales growth

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_fundamentals.py
```

**Duration**: ~10-15 minutes (depends on data source rate limits)

**When to use**:
- Load fundamental data for value investing features
- Update quarterly financial metrics
- Fundamental analysis required for predictions

**Tables Updated**:
- `market_data.fundamentals`

**Note**: Data sourced from Screener.in, subject to rate limiting.

---

### backfill_sentiment.py

**Purpose**: Backfill news sentiment data from Economic Times

**What it does**:
- Fetches news articles for each stock
- Computes sentiment scores (positive/negative/neutral)
- Loads last 30 days by default
- Stores article metadata and scores

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_sentiment.py
```

**Duration**: ~15-20 minutes

**When to use**:
- Load news-based sentiment signals
- Update sentiment for recent market events
- Sentiment features required for predictions

**Tables Updated**:
- `market_data.news_sentiment`

**Parameters**:
- Default: Last 30 days
- Customizable via `days_back` parameter

---

### seed_sample_data.py

**Purpose**: Generate synthetic test data for development

**What it does**:
- Creates realistic synthetic OHLCV data
- Simulates price movements, volume, volatility
- Useful for testing without real market data
- Faster than real data backfill

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/seed_sample_data.py
```

**Duration**: ~2-3 minutes

**When to use**:
- Development and testing
- CI/CD pipelines
- Feature development without real data
- Demonstrating system functionality

**Data Characteristics**:
- Follows realistic price distributions
- Includes volume patterns
- Simulates trends and reversals
- No real market correlation

---

## Workflow Guides

### Initial Setup (First Time)

```bash
# 1. Ensure database is initialized
docker exec trading_worker python scripts/setup/init_database.py

# 2. Run migrations
docker exec trading_worker python scripts/setup/run_migrations.py

# 3. Configure trading universe
docker exec trading_worker python scripts/manage_universe.py sync-to-db standard_trading

# 4. Run comprehensive backfill (30-60 minutes)
docker exec trading_worker python scripts/backfill/backfill_all_data.py

# 5. Verify data loaded
docker exec trading_postgres psql -U trader -d trading_system -c \
  "SELECT COUNT(*) FROM market_data.daily_ohlcv;"

docker exec trading_postgres psql -U trader -d trading_system -c \
  "SELECT COUNT(*) FROM market_data.cross_asset;"

# 6. Generate features
docker exec trading_worker python scripts/tests/features/test_features.py

# 7. Train models
docker exec trading_worker python scripts/production/train_models.py
```

### Incremental Data Updates

```bash
# Update equity data only (faster)
docker exec trading_worker python scripts/backfill/backfill_data.py

# Update cross-asset indicators
docker exec trading_worker python scripts/backfill/backfill_cross_asset.py

# Update sentiment (last 7 days)
docker exec trading_worker python scripts/backfill/backfill_sentiment.py

# Update fundamentals (quarterly)
docker exec trading_worker python scripts/backfill/backfill_fundamentals.py
```

### Selective Backfill

If you only need specific data types:

```bash
# Just equity OHLCV
python scripts/backfill/backfill_data.py

# Just cross-asset for macro features
python scripts/backfill/backfill_cross_asset.py

# Just fundamentals for value signals
python scripts/backfill/backfill_fundamentals.py

# Just sentiment for news signals
python scripts/backfill/backfill_sentiment.py
```

## Data Sources

| Data Type | Primary Source | Fallback | Update Frequency |
|-----------|---------------|----------|------------------|
| Equity OHLCV | NSE Bhavcopy | Yahoo Finance | Daily |
| Cross-asset | Yahoo Finance | - | Daily |
| Fundamentals | Screener.in | - | Quarterly |
| Sentiment | Economic Times | - | Daily |

## Database Tables

Backfill scripts populate these tables:

- `market_data.daily_ohlcv` - Equity OHLCV data
- `market_data.cross_asset` - Macro indicators
- `market_data.fundamentals` - Financial metrics
- `market_data.news_sentiment` - News sentiment scores

## Validation Queries

### Check Data Freshness

```sql
-- Most recent OHLCV data
SELECT symbol, MAX(date) as latest_date, COUNT(*) as days
FROM market_data.daily_ohlcv
GROUP BY symbol
ORDER BY latest_date DESC
LIMIT 10;

-- Cross-asset data freshness
SELECT asset_type, MAX(date) as latest_date, COUNT(*) as data_points
FROM market_data.cross_asset
GROUP BY asset_type;

-- Fundamentals availability
SELECT COUNT(*) as stocks_with_fundamentals
FROM market_data.fundamentals
WHERE updated_at > NOW() - INTERVAL '90 days';

-- Sentiment data coverage
SELECT symbol, COUNT(*) as news_count,
       MIN(published_date) as earliest,
       MAX(published_date) as latest
FROM market_data.news_sentiment
GROUP BY symbol
ORDER BY news_count DESC
LIMIT 10;
```

### Data Quality Checks

```sql
-- Check for NULL prices
SELECT symbol, date, open, high, low, close
FROM market_data.daily_ohlcv
WHERE close IS NULL OR close = 0
ORDER BY date DESC
LIMIT 10;

-- Check for price anomalies (gaps > 20%)
SELECT symbol, date, close,
       LAG(close) OVER (PARTITION BY symbol ORDER BY date) as prev_close,
       (close - LAG(close) OVER (PARTITION BY symbol ORDER BY date)) /
       LAG(close) OVER (PARTITION BY symbol ORDER BY date) * 100 as pct_change
FROM market_data.daily_ohlcv
WHERE ABS((close - LAG(close) OVER (PARTITION BY symbol ORDER BY date)) /
          LAG(close) OVER (PARTITION BY symbol ORDER BY date)) > 0.20
ORDER BY date DESC
LIMIT 10;

-- Check volume data
SELECT symbol, date, volume
FROM market_data.daily_ohlcv
WHERE volume = 0 OR volume IS NULL
ORDER BY date DESC
LIMIT 10;
```

## Troubleshooting

### Issue: NSE Data Fetch Fails

**Symptom**: Errors fetching from NSE bhavcopy

**Solution**:
1. Yahoo Finance fallback should activate automatically
2. Check NSE website availability
3. Verify date format (NSE requires specific format)
4. Check network connectivity

```bash
# Test NSE connectivity
docker exec trading_worker python scripts/tests/data_sources/test_nse_archives.py
```

### Issue: Yahoo Finance Rate Limits

**Symptom**: HTTP 429 errors or frequent failures

**Solution**:
1. Add delays between requests
2. Reduce batch size
3. Spread backfill over multiple sessions

### Issue: Fundamentals Scraping Fails

**Symptom**: No fundamental data loaded

**Solution**:
1. Screener.in may have rate limits
2. Check website structure (scrapers may need updates)
3. Run in smaller batches

### Issue: Sentiment Data Incomplete

**Symptom**: Few news articles found

**Solution**:
1. Economic Times may have limited historical data
2. Check date range (older data may not be available)
3. Verify scraper logic for website changes

### Issue: Database Connection Errors

**Symptom**: "Connection refused" or "Too many connections"

**Solution**:
```bash
# Check database status
docker-compose ps postgres

# Restart database
docker-compose restart postgres

# Check connections
docker exec trading_postgres psql -U trader -d trading_system -c \
  "SELECT COUNT(*) FROM pg_stat_activity;"
```

### Issue: Disk Space Full

**Symptom**: "No space left on device"

**Solution**:
```bash
# Check disk usage
df -h

# Clean old Docker images
docker system prune -a

# Check database size
docker exec trading_postgres psql -U trader -d trading_system -c \
  "SELECT pg_size_pretty(pg_database_size('trading_system'));"
```

## Performance Tips

1. **Use Comprehensive Backfill**: `backfill_all_data.py` is more efficient than running individual scripts

2. **Parallel Execution**: For large universes, consider parallelizing by symbol

3. **Incremental Updates**: After initial backfill, use incremental updates for daily data

4. **Monitor Progress**: Backfill scripts log progress to stdout

5. **Database Indexing**: Ensure indexes exist on date and symbol columns

## Configuration

Backfill behavior can be configured in:

- **Date Range**: Modify `start_date` and `end_date` in scripts
- **Symbol Universe**: Use `config/universes.yaml` or pass `symbols` parameter
- **Data Sources**: Configure in `lib/config/settings.py`

## Automated Backfill

For production use, consider automating backfill via Prefect workflows:

- Daily data refresh: Automated at 16:00 IST (Mon-Fri)
- Weekly fundamentals: Automated on Mondays
- Sentiment updates: Daily after market close

See `flows/automated_data_refresh.py` for implementation.

## Support

For issues or questions:
1. Check troubleshooting section above
2. Review script logs in Docker output
3. Check database logs: `docker-compose logs postgres`
4. Validate data sources in integration tests
5. Consult main [scripts/README.md](../README.md)
