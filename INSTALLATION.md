# Trading System Installation Guide

Complete end-to-end installation and setup guide for the trading system.

**Estimated Time**: 45-60 minutes (including data backfill)

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation Steps](#installation-steps)
3. [Initial Setup](#initial-setup)
4. [Data Backfill](#data-backfill)
5. [Model Training](#model-training)
6. [Automated Workflows](#automated-workflows)
7. [Verification](#verification)
8. [Troubleshooting](#troubleshooting)
9. [Daily Operations](#daily-operations)

---

## Prerequisites

### System Requirements

**Operating System**:
- Linux (Ubuntu 20.04+ recommended)
- macOS (10.15+)
- Windows 10/11 with WSL2

**Hardware**:
- CPU: 4+ cores recommended
- RAM: 8GB minimum, 16GB recommended
- Disk: 20GB free space

**Software**:
- Docker 20.10+
- Docker Compose 2.0+
- Git

### Installation of Prerequisites

#### Ubuntu/Debian
```bash
# Update package list
sudo apt update

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo apt install docker-compose-plugin

# Install Git
sudo apt install git

# Logout and login for group changes to take effect
```

#### macOS
```bash
# Install Homebrew (if not installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Docker Desktop
brew install --cask docker

# Install Git
brew install git
```

#### Windows (WSL2)
```powershell
# Install WSL2
wsl --install

# Inside WSL2 Ubuntu terminal, follow Ubuntu instructions above
```

### Verify Prerequisites

```bash
# Check Docker
docker --version
# Should output: Docker version 20.10.x or higher

# Check Docker Compose
docker compose version
# Should output: Docker Compose version v2.x.x or higher

# Check Git
git --version
# Should output: git version 2.x.x or higher
```

---

## Installation Steps

### Step 1: Clone Repository

```bash
# Navigate to your workspace
cd ~/workspace  # or your preferred directory

# Clone the repository
git clone <repository-url> trading-system
cd trading-system
```

---

### Step 2: Environment Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env file
nano .env  # or vim, code, etc.
```

**Required Configuration** (`.env`):
```bash
# Database
DATABASE_URL=postgresql://trader:tradingpass@postgres:5432/trading_system
POSTGRES_USER=trader
POSTGRES_PASSWORD=tradingpass
POSTGRES_DB=trading_system

# Redis
REDIS_URL=redis://redis:6379/0

# Prefect
PREFECT_API_URL=http://prefect-server:4200/api

# MLflow
MLFLOW_TRACKING_URI=http://mlflow:5000

# Python
PYTHONPATH=/app:/app/lib
```

**Save and exit** (Ctrl+X, then Y, then Enter in nano)

---

### Step 3: Create Data Directories

```bash
# Create required directories
mkdir -p data/raw/ohlcv
mkdir -p data/processed/features
mkdir -p data/models
mkdir -p logs
mkdir -p models/saved

# Set permissions
chmod -R 755 data logs models
```

---

### Step 4: Start Services

```bash
# Start all Docker services
docker-compose -f docker-compose.dev.yml up -d

# This will start:
# - PostgreSQL (database)
# - Redis (caching)
# - Prefect Server (workflow orchestration)
# - Worker (task execution)
# - MLflow (model tracking)
# - Jupyter (optional notebooks)
```

**Expected output**:
```
Creating network "trading-system_default" ... done
Creating trading_postgres ... done
Creating trading_redis    ... done
Creating prefect_server   ... done
Creating trading_worker   ... done
Creating mlflow           ... done
Creating jupyter          ... done
```

---

### Step 5: Wait for Services to Start

```bash
# Wait for services to be healthy (2-3 minutes)
echo "Waiting for services to start..."
sleep 30

# Verify all services are running
docker-compose ps
```

**Expected output**: All services should show status "Up"

---

## Initial Setup

### Step 6: Initialize Database

```bash
# Run database initialization
docker exec trading_worker python scripts/setup/init_database.py
```

**Expected output**:
```
Initializing database schema...
Creating schemas: market_data, features, predictions, monitoring, reference
Creating tables...
Setting up TimescaleDB hypertables...
✅ Database initialized successfully
```

**Duration**: ~10 seconds

---

### Step 7: Run Database Migrations

```bash
# Apply all database migrations
docker exec trading_worker python scripts/setup/run_migrations.py
```

**Expected output**:
```
Running migrations...
✅ 001_create_schema.sql
✅ 002_create_ohlcv_table.sql
✅ 003_create_cross_asset_table.sql
✅ 004_create_fundamentals_table.sql
✅ 005_create_analyst_sentiment_tables.sql
✅ 006_create_symbol_registry.sql
✅ 007_create_workflow_logging.sql
All migrations complete!
```

**Duration**: ~5 seconds

---

### Step 8: Configure Stock Universe

```bash
# Register stock universe to database
docker exec trading_worker python scripts/manage_universe.py sync-to-db standard_trading

# Verify universe
docker exec trading_worker python scripts/manage_universe.py list-symbols standard_trading
```

**Expected output**:
```
Syncing universe 'standard_trading' to database...
✅ Registered 50 symbols

SYMBOLS IN UNIVERSE: standard_trading
RELIANCE    TCS         HDFCBANK    INFY        ICICIBANK
BHARTIARTL  ITC         KOTAKBANK   LT          AXISBANK
...
Total symbols: 50
```

---

### Step 9: Verify Setup

```bash
# Run verification script
bash scripts/setup/verify_setup.sh
```

**Expected output**:
```
============================================
Trading System Setup Verification
============================================

✅ PostgreSQL is ready
✅ Redis is ready
✅ Database schema initialized
✅ Migrations applied
✅ Stock universe configured

All checks passed!
```

---

## Data Backfill

### Step 10: Backfill Historical Data

**This is the longest step (30-60 minutes)**

```bash
# Run comprehensive backfill
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

**What this does**:
1. Fetches 6 months of equity OHLCV for 50 stocks (NSE + Yahoo fallback)
2. Fetches cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)
3. Fetches fundamental metrics (P/E, ROE, etc.) from Screener.in
4. Fetches news sentiment (last 30 days) from Economic Times

**Expected output**:
```
================================================================================
COMPREHENSIVE DATA BACKFILL
================================================================================
This will backfill:
  1. Equity OHLCV (6 months)
  2. Cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)
  3. Fundamentals (P/E, ROE, etc.)
  4. News sentiment (last 30 days)
================================================================================

1. Initializing database connection...
✅ Connected

3. Backfilling equity OHLCV data...
   Date range: 2025-06-28 to 2025-12-28
   Progress: [████████████████████] 100% (50/50 stocks)
   ✅ Equity: 9,000 rows, 95.5% success

4. Backfilling cross-asset data...
   ✅ Cross-asset: 1,080 data points

5. Backfilling fundamentals...
   ✅ Fundamentals: 50 stocks

6. Backfilling news sentiment...
   ✅ Sentiment: 250 news items

================================================================================
✅ COMPREHENSIVE BACKFILL COMPLETE
================================================================================
Summary:
  • Equity OHLCV: 9,000 rows
  • Cross-asset: 1,080 data points
  • Fundamentals: 50 stocks
  • Sentiment: 250 news items
================================================================================
```

**Duration**: 30-60 minutes

---

### Step 11: Verify Data Loaded

```bash
# Check data in database
docker exec trading_postgres psql -U trader -d trading_system << EOF
-- Check OHLCV data
SELECT COUNT(*) as ohlcv_rows FROM market_data.daily_ohlcv;

-- Check cross-asset data
SELECT COUNT(*) as cross_asset_rows FROM market_data.cross_asset;

-- Check fundamentals
SELECT COUNT(*) as fundamentals_count FROM market_data.fundamentals;

-- Check sentiment
SELECT COUNT(*) as sentiment_count FROM market_data.news_sentiment;
EOF
```

**Expected output**:
```
 ohlcv_rows
------------
       9000

 cross_asset_rows
------------------
             1080

 fundamentals_count
--------------------
                 50

 sentiment_count
-----------------
             250
```

---

## Model Training

### Step 12: Generate Features

```bash
# Test feature generation
docker exec trading_worker python scripts/tests/features/test_features.py
```

**Expected output**:
```
Testing feature generation...
Loading data...
✅ Loaded 9,000 rows

Generating technical features...
✅ 43 technical features generated

Generating cross-asset features...
✅ 18 cross-asset features generated

Generating fundamental features...
✅ 24 fundamental features generated

Generating sentiment features...
✅ 12 sentiment features generated

✅ Total: 97 features generated
All feature tests passed!
```

**Duration**: ~5 minutes

---

### Step 13: Train ML Models

```bash
# Train HMM + GBDT models
docker exec trading_worker python scripts/production/train_models.py
```

**Expected output**:
```
================================================================================
MODEL TRAINING PIPELINE
================================================================================

1. Initializing database...
✅ Connected

2. Creating feature pipeline...
✅ Pipeline ready

3. Training HMM Regime Detector...
   Loading data from 2025-06-28 to 2025-12-28
   ✅ Loaded 180 days of data
   Training HMM model...
   ✅ HMM model trained and saved to /app/models/saved/hmm_regime_detector.pkl
   States: 3

4. Training GBDT Forecaster...
   Loading features for 10 stocks
   Date range: 2025-06-28 to 2025-12-28
   Generating complete feature set...
   ✅ Generated 5,000 rows with 97 features

   Training GBDT model...
   ✅ GBDT model trained and saved to /app/models/saved/gbdt_forecaster.pkl
   Features used: 97

================================================================================
✅ MODEL TRAINING COMPLETE
================================================================================

Trained models:
  1. HMM Regime Detector: /app/models/saved/hmm_regime_detector.pkl
  2. GBDT Forecaster: /app/models/saved/gbdt_forecaster.pkl

Next steps:
  - Run daily predictions
  - Set up automated retraining
  - Deploy for live trading
================================================================================
```

**Duration**: ~10-15 minutes

---

### Step 14: Generate Predictions

```bash
# Test prediction generation
docker exec trading_worker python scripts/production/generate_predictions.py
```

**Expected output**:
```
Generating predictions for next trading day...
✅ Generated predictions for 50 stocks
Top 10 stocks to buy:
  1. RELIANCE (score: 0.85)
  2. TCS (score: 0.82)
  3. INFY (score: 0.78)
  ...
Predictions saved to database.
```

**Duration**: ~2 minutes

---

## Automated Workflows

### Step 15: Deploy Prefect Workflows

```bash
# Deploy automated workflows
docker exec trading_worker bash scripts/production/deploy_flows.sh
```

**Expected output**:
```
================================================
Prefect Automated Workflows Setup
================================================

⏳ Waiting for Prefect server to be ready...
✅ Prefect server is ready

================================================
1. Creating Work Pool
================================================
📦 Creating 'default' work pool (type: process)...
✅ Work pool created

================================================
2. Deploying Flows
================================================

📋 Deploying: daily-health-check
✅ Deployment successful

📋 Deploying: daily-data-refresh
✅ Deployment successful

📋 Deploying: weekly-model-retrain
✅ Deployment successful

================================================
3. Verification
================================================

📊 Current Deployments:
  • daily-health-check/daily-health-check
  • daily-data-refresh/daily-data-refresh
  • weekly-model-retrain/weekly-model-retrain

================================================
✅ Setup Complete!
================================================

Next steps:
  1. Prefect UI: http://localhost:4200
  2. Start worker: prefect worker start -p default
  3. Monitor workflows in the UI
```

**Duration**: ~1 minute

---

### Step 16: Verify Prefect Worker

```bash
# Check worker is running
docker logs trading_worker --tail 20
```

**Expected output** (should include):
```
Worker 'xxx' started! Polling for work from work pool 'default'...
```

---

## Verification

### Step 17: Access Services

Open your browser and verify these URLs:

| Service | URL | Credentials |
|---------|-----|-------------|
| Prefect UI | http://localhost:4200 | No login required |
| MLflow | http://localhost:5000 | No login required |
| Jupyter | http://localhost:8888 | Token in logs |

```bash
# Get Jupyter token
docker logs jupyter 2>&1 | grep "token="
```

---

### Step 18: Test Workflows

```bash
# Manually trigger health check
docker exec trading_worker prefect deployment run daily-health-check/daily-health-check

# Watch execution in Prefect UI
# Open http://localhost:4200/runs
```

**Expected**: Workflow runs successfully in Prefect UI

---

### Step 19: Run Integration Test

```bash
# Run end-to-end pipeline test
docker exec trading_worker python scripts/tests/integration/test_pipeline.py
```

**Expected output**:
```
Loading sample data...
✅ 1,000 rows loaded

Generating features...
✅ 97 features generated

Training HMM model...
✅ HMM trained (3 states)

Training GBDT model...
✅ GBDT trained (100 trees)

Generating predictions...
✅ Predictions generated for 10 stocks

All tests passed!
```

**Duration**: ~10-15 minutes

---

## Troubleshooting

### Common Issues

#### Issue: Docker services won't start

**Symptoms**:
```
ERROR: port is already allocated
```

**Solution**:
```bash
# Check what's using the port
sudo lsof -i :5432  # PostgreSQL
sudo lsof -i :6379  # Redis
sudo lsof -i :4200  # Prefect

# Stop conflicting services or change ports in docker-compose.dev.yml
```

---

#### Issue: Database connection errors

**Symptoms**:
```
psycopg2.OperationalError: connection refused
```

**Solution**:
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Restart PostgreSQL
docker-compose restart postgres

# Wait 10 seconds
sleep 10

# Retry initialization
docker exec trading_worker python scripts/setup/init_database.py
```

---

#### Issue: Backfill fails with SSL errors

**Symptoms**:
```
SSL: CERTIFICATE_VERIFY_FAILED
```

**Solution**:
This is expected for NSE (SSL errors from Docker). Yahoo Finance fallback will automatically activate and provide the same data.

**Verification**:
```bash
# Check success rate in backfill output
# Should show ~95% success (some failures are normal)
```

---

#### Issue: Prefect worker not starting

**Symptoms**:
```
Work pool 'default' does not exist
```

**Solution**:
```bash
# Re-run deployment script
docker exec trading_worker bash scripts/production/deploy_flows.sh

# Restart worker
docker-compose restart worker
```

---

#### Issue: Out of disk space

**Symptoms**:
```
No space left on device
```

**Solution**:
```bash
# Clean Docker images and volumes
docker system prune -a --volumes

# Check available space
df -h
```

---

### Nuclear Reset

If everything fails, perform a complete reset:

```bash
# Stop all services
docker-compose down -v

# Remove all data (WARNING: DELETES EVERYTHING)
rm -rf data/ logs/ models/

# Start fresh installation from Step 3
```

---

## Daily Operations

### Automated Schedule

Once set up, these workflows run automatically:

| Time (IST) | Workflow | Purpose |
|------------|----------|---------|
| 09:00 daily | Health Check | Validate system before market opens |
| 16:00 Mon-Fri | Data Refresh | Fetch latest OHLCV after market close |
| 18:00 Monday | Model Retrain | Weekly model update (requires manual approval) |

### Manual Operations

#### Update Data
```bash
docker exec trading_worker python scripts/backfill/backfill_data.py
```

#### Retrain Models
```bash
docker exec trading_worker python scripts/production/train_models.py
```

#### Generate Predictions
```bash
docker exec trading_worker python scripts/production/generate_predictions.py
```

#### Check System Health
```bash
bash scripts/setup/verify_setup.sh
```

---

## Next Steps

1. **Monitor Workflows**: Check Prefect UI daily at http://localhost:4200
2. **Review Predictions**: Query `predictions.forecast_5day` table
3. **Approve Model Retraining**: Review metrics in Prefect UI before approving weekly retrain
4. **Customize Universe**: Edit `config/universes.yaml` to add/remove stocks

---

## Support

- **Troubleshooting**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Implementation Details**: [IMPLEMENTATION.md](IMPLEMENTATION.md)
- **Scripts Documentation**: [scripts/README.md](scripts/README.md)
- **Project Summary**: [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)

---

## Installation Complete! 🎉

Your trading system is now fully installed and operational.

**What you have**:
- ✅ 6 months of historical data (50 stocks)
- ✅ 97 features across 4 categories
- ✅ 2 trained ML models (HMM + GBDT)
- ✅ 3 automated workflows
- ✅ Complete monitoring and logging

**Ready for**: Daily predictions, portfolio optimization (Phase 3), and risk management (Phase 4).


```
docker exec -i trading_postgres psql -U trader -d trading_system << 'EOF'
-- Comprehensive data verification
\echo '=========================================='
\echo 'DATA VERIFICATION AFTER BACKFILL'
\echo '=========================================='
\echo ''

-- 1. OHLCV data
\echo '1. EQUITY OHLCV DATA'
SELECT 
  COUNT(*) as total_rows,
  COUNT(DISTINCT symbol) as unique_symbols,
  MIN(time::date) as earliest_date,
  MAX(time::date) as latest_date,
  ROUND(AVG(volume)::numeric, 0) as avg_volume
FROM market_data.equity_ohlcv;

\echo ''
\echo 'Top 10 symbols by data points:'
SELECT 
  symbol,
  COUNT(*) as rows,
  MIN(time::date) as earliest,
  MAX(time::date) as latest
FROM market_data.equity_ohlcv
GROUP BY symbol
ORDER BY COUNT(*) DESC
LIMIT 10;

\echo ''

-- 2. Cross-asset data
\echo '2. CROSS-ASSET DATA'
SELECT 
  COUNT(*) as total_rows,
  COUNT(DISTINCT asset) as unique_assets,
  MIN(time::date) as earliest_date,
  MAX(time::date) as latest_date
FROM market_data.cross_asset;

\echo ''
\echo 'Cross-asset breakdown:'
SELECT 
  asset,
  COUNT(*) as rows,
  MIN(time::date) as earliest,
  MAX(time::date) as latest
FROM market_data.cross_asset
GROUP BY asset
ORDER BY asset;

\echo ''

-- 3. Fundamentals data
\echo '3. FUNDAMENTALS DATA'
SELECT 
  COUNT(*) as total_rows,
  COUNT(DISTINCT symbol) as unique_symbols,
  MIN(as_of_date) as earliest_date,
  MAX(as_of_date) as latest_date
FROM market_data.fundamentals;

\echo ''
\echo 'Sample fundamentals (5 symbols):'
SELECT 
  symbol,
  COUNT(*) as quarters,
  MIN(as_of_date) as earliest,
  MAX(as_of_date) as latest
FROM market_data.fundamentals
GROUP BY symbol
ORDER BY COUNT(*) DESC
LIMIT 5;

\echo ''

-- 4. Sentiment data
\echo '4. NEWS SENTIMENT DATA'
SELECT 
  COUNT(*) as total_rows,
  COUNT(DISTINCT symbol) as unique_symbols
FROM market_data.news_sentiment;

\echo ''

-- 5. Symbols registry
\echo '5. SYMBOL REGISTRY'
SELECT 
  COUNT(*) as total_symbols,
  COUNT(DISTINCT exchange) as exchanges
FROM market_data.symbols;

\echo ''
\echo '=========================================='
\echo 'SUMMARY'
\echo '=========================================='
EOF
```