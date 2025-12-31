# Data Ingestion Flows

Automated market data ingestion using Prefect for scheduling and orchestration.

## Overview

The data ingestion pipeline fetches daily OHLCV (Open, High, Low, Close, Volume) data for Indian equity markets:

- **Primary Source**: NSE Archives (bhav copies) - Most reliable, works from Docker
- **Fallback Source**: Yahoo Finance with curl_cffi - For missing data

## Architecture

```
┌─────────────────┐
│  Prefect Flow   │
│  (Scheduled)    │
└────────┬────────┘
         │
         ├──► Fetch Symbols (Nifty 50/100/All)
         │
         ├──► Fetch Data (NSE Archives + Yahoo fallback)
         │
         ├──► Validate Data (OHLC checks, remove nulls)
         │
         ├──► Transform Data (Match DB schema)
         │
         ├──► Load to TimescaleDB (Upsert on conflict)
         │
         └──► Log Results (monitoring.data_ingestion_log)
```

## Database Schema

### Tables

**market_data.equity_ohlcv** (TimescaleDB hypertable)
- Primary table for equity OHLCV data
- Partitioned by time (1 month chunks)
- Compressed after 7 days
- Unique constraint on (symbol, time)

**market_data.symbols**
- Master symbol table
- Metadata: name, sector, Nifty membership, etc.

**monitoring.data_ingestion_log**
- Tracks all ingestion runs
- Success/failure, row counts, duration, errors

## Flows

### 1. Historical Backfill

**Purpose**: Backfill historical data for a date range

**Deployment**: `historical-backfill`

**Usage**:
```python
# Via Python
from flows.data_ingestion import historical_backfill_flow

historical_backfill_flow(
    start_date="2024-01-01",
    end_date="2024-12-27",
    symbol_list="nifty50",  # or "nifty100", "all", or "RELIANCE,TCS,INFY"
    use_yahoo_fallback=True
)
```

```bash
# Via Prefect CLI
prefect deployment run historical-backfill/historical-backfill \
    --param start_date="2024-01-01" \
    --param end_date="2024-12-27" \
    --param symbol_list="nifty50"
```

### 2. Daily Data Update

**Purpose**: Daily update after market close

**Deployment**: `daily-update`

**Schedule**: Mon-Fri at 4:00 PM UTC (9:30 PM IST)

**Usage**:
```python
# Via Python
from flows.data_ingestion import daily_data_update_flow

# Update yesterday's data
daily_data_update_flow()

# Update specific date
daily_data_update_flow(date="2024-12-26")
```

```bash
# Via Prefect CLI
prefect deployment run daily-update/daily-update

# With custom date
prefect deployment run daily-update/daily-update \
    --param date="2024-12-26"
```

### 3. Weekly Refresh

**Purpose**: Weekly full refresh to catch missed updates

**Deployment**: `weekly-refresh`

**Schedule**: Sunday at 6:00 AM UTC (11:30 AM IST)

**Symbols**: Nifty 100

## Setup Instructions

### 1. Initialize Database Schema

```bash
# From host machine
docker exec trading_worker python scripts/init_database.py
```

This creates:
- Schemas: `market_data`, `monitoring`
- Tables: `equity_ohlcv`, `index_ohlcv`, `symbols`, `data_ingestion_log`
- TimescaleDB hypertables with compression

### 2. Test Data Ingestion

```bash
# Run test suite
docker exec trading_worker python scripts/test_data_ingestion.py
```

Tests:
1. ✅ Database initialization
2. ✅ Data fetching (NSE + Yahoo)
3. ✅ Data validation
4. ✅ Loading to database
5. ✅ Querying data

### 3. Run Historical Backfill

```bash
# Backfill last 6 months for Nifty 50
docker exec trading_worker python -c "
from flows.data_ingestion import historical_backfill_flow
from datetime import datetime, timedelta

end_date = datetime.now()
start_date = end_date - timedelta(days=180)

historical_backfill_flow(
    start_date=start_date.strftime('%Y-%m-%d'),
    end_date=end_date.strftime('%Y-%m-%d'),
    symbol_list='nifty50'
)
"
```

### 4. Deploy Scheduled Flows

```bash
# Deploy all flows
cd /app/flows
prefect deploy --all

# Or deploy individually
prefect deploy -n daily-update
prefect deploy -n weekly-refresh
```

### 5. Start Prefect Agent

```bash
# Agent should already be running in worker container
# Check status:
docker logs trading_worker

# If needed, restart:
docker-compose -f docker-compose.dev.yml restart worker
```

## Monitoring

### Check Ingestion Logs

```sql
-- Recent ingestion runs
SELECT
    ingestion_time,
    data_source,
    rows_ingested,
    rows_failed,
    duration_seconds,
    success,
    error_message
FROM monitoring.data_ingestion_log
ORDER BY ingestion_time DESC
LIMIT 10;
```

### Check Data Completeness

```sql
-- Count rows by symbol
SELECT symbol, COUNT(*) as row_count
FROM market_data.equity_ohlcv
GROUP BY symbol
ORDER BY row_count DESC;

-- Check date coverage
SELECT
    symbol,
    MIN(time::date) as first_date,
    MAX(time::date) as last_date,
    COUNT(*) as days
FROM market_data.equity_ohlcv
GROUP BY symbol
ORDER BY symbol;
```

### Check Latest Data

```sql
-- Latest data for each symbol
SELECT DISTINCT ON (symbol)
    symbol,
    time::date as date,
    close,
    volume,
    data_source
FROM market_data.equity_ohlcv
ORDER BY symbol, time DESC;
```

## Troubleshooting

### Issue: No data fetched

**Cause**: NSE archives not available for requested date (holiday, weekend, or too recent)

**Solution**:
- NSE bhav copies are published 1-2 days after trading day
- Use `use_yahoo_fallback=True` to fetch from Yahoo Finance
- Check NSE holiday calendar

### Issue: Yahoo Finance blocked

**Cause**: Even with curl_cffi, Yahoo may still detect and block requests

**Solution**:
- Increase rate_limit_delay in YahooFetcher
- Use NSE Archives as primary source
- Run backfill in smaller date ranges

### Issue: Database connection error

**Cause**: TimescaleDB not ready or connection settings incorrect

**Solution**:
```bash
# Check database is running
docker-compose -f docker-compose.dev.yml ps db

# Check database logs
docker-compose -f docker-compose.dev.yml logs db

# Verify connection settings
docker exec trading_worker env | grep DATABASE_URL
```

### Issue: Prefect flow not running

**Cause**: Agent not started or deployment not created

**Solution**:
```bash
# Check agent status
docker exec trading_worker prefect agent ls

# Check deployments
docker exec trading_worker prefect deployment ls

# Re-deploy
docker exec trading_worker sh -c "cd /app/flows && prefect deploy --all"
```

## Data Quality

### Validation Checks

1. **Required columns present**: time, symbol, OHLC, volume
2. **No null values**: In critical columns
3. **OHLC relationships**:
   - High >= Low
   - Open <= High and Open >= Low
   - Close <= High and Close >= Low
4. **Positive volume**: volume >= 0
5. **Deduplication**: Unique (symbol, time) pairs

### Data Sources

| Source | Reliability | Speed | Coverage |
|--------|-------------|-------|----------|
| NSE Archives | ✅ Excellent | ⚡ Fast | Last ~10 years |
| Yahoo Finance | ⚠️ Good | 🐌 Slow | Historical (all) |

### Success Metrics

Target SLA:
- **Success Rate**: > 99% rows ingested successfully
- **Completeness**: > 95% of Nifty 50 symbols updated daily
- **Latency**: Data available within 4 hours of market close

## Next Steps

After data ingestion is working:

1. **Feature Engineering**: Compute technical indicators (RSI, MACD, etc.)
2. **Model Deployment**: Deploy HMM regime detector and GBDT forecaster
3. **Backtesting**: Run strategy backtests with historical data
4. **Live Trading**: Connect to broker API for live trading

## Files

- `data_ingestion.py` - Prefect flows (backfill, daily update)
- `deployments.yaml` - Deployment configurations
- `../lib/data/equity_ingestion.py` - Ingestion logic
- `../lib/models/market_data.py` - Database models
- `../scripts/init_database.py` - Schema initialization
- `../scripts/test_data_ingestion.py` - Test suite


## Deployment Commands
### Method 1: Deploy from YAML (Declarative)

```bash
# Deploy ALL flows from a YAML file
docker exec trading_worker sh -c "cd /app/flows && prefect deploy --all"

# Deploy specific flow by name
docker exec trading_worker sh -c "cd /app/flows && prefect deploy -n daily-update"

# Deploy from specific YAML file
docker exec trading_worker sh -c "cd /app/flows && prefect deploy -f deployments.yaml --all"
```

## Method 2: Use Deployment Script (Current Method)
Your system currently uses scripts/production/deploy_flows.sh:

```bash
docker exec trading_worker bash /app/scripts/production/deploy_flows.sh
```

This script uses CLI commands instead of YAML:

```bash
prefect deploy flows/health_check.py:daily_health_check_flow \
    --name daily-health-check \
    --pool default \
    --cron "30 3 * * *" \
    --timezone "UTC"
```

## Method 3: Direct CLI Deployment

```bash
# Deploy a single flow directly (no YAML needed)
docker exec trading_worker prefect deploy \
    flows/automated_model_retrain.py:weekly_model_retrain_flow \
    --name weekly-model-retrain \
    --pool default \
    --cron "30 12 * * 1"
```

## Complete Deployment Workflow

```bash
# 1. Verify Prefect server is running
docker-compose -f docker-compose.dev.yml ps prefect-server

# 2. Deploy flows (choose one method):

# Option A: Use deployment script (current method)
docker exec trading_worker bash /app/scripts/production/deploy_flows.sh

# Option B: Deploy from YAML
docker exec trading_worker sh -c "cd /app/flows && prefect deploy --all"

# 3. Verify deployments
docker exec trading_worker prefect deployment ls

# 4. Check schedules in Prefect UI
# Open browser: http://localhost:4200
```