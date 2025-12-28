# Trading System Scripts

This directory contains scripts for setup, production operations, data backfilling, testing, and monitoring the trading system.

## Quick Reference

| Script | Category | Purpose | When to Use |
|--------|----------|---------|-------------|
| [quickstart.sh](#quickstartsh) | Setup | Initialize development environment | First-time setup |
| [verify_setup.sh](#verify_setupsh) | Setup | Validate system configuration | After setup |
| [fix_issues.sh](#fix_issuessh) | Setup | Troubleshoot common problems | When services fail |
| [init_database.py](#init_databasepy) | Setup | Initialize database schema | First-time DB setup |
| [init_db.sql](#init_dbsql) | Setup | Core schema definition | Referenced by init_database.py |
| [run_migrations.py](#run_migrationspy) | Setup | Apply database migrations | Schema updates |
| [deploy_flows.sh](#deploy_flowssh) | Production | Deploy Prefect workflows | Setup automated workflows |
| [manage_universe.py](#manage_universepy) | Production | Manage stock universes | Configure trading symbols |
| [train_models.py](#train_modelspy) | Production | Train ML models | Weekly model training |
| [generate_predictions.py](#generate_predictionspy) | Production | Generate daily signals | Daily predictions |
| [backfill_all_data.py](#backfill_all_datapy) | Backfill | Comprehensive data backfill | Initial data load |
| [backfill_data.py](#backfill_datapy) | Backfill | Simple equity OHLCV backfill | Quick equity data load |
| [backfill_cross_asset.py](#backfill_cross_assetpy) | Backfill | Cross-asset data (indices, forex) | Load macro indicators |
| [backfill_fundamentals.py](#backfill_fundamentalspy) | Backfill | Fundamental metrics | Load P/E, ROE, etc. |
| [backfill_sentiment.py](#backfill_sentimentpy) | Backfill | News sentiment data | Load sentiment signals |
| [seed_sample_data.py](#seed_sample_datapy) | Backfill | Generate synthetic test data | Testing without real data |
| [test_data_ingestion.py](#test_data_ingestionpy) | Testing | Test data ingestion pipeline | Validate data loading |
| [test_ingestion.py](#test_ingestionpy) | Testing | Test NSE/Yahoo data fetch | Validate data sources |
| [test_pipeline.py](#test_pipelinepy) | Testing | End-to-end pipeline test | Full workflow validation |
| [test_features.py](#test_featurespy) | Testing | Test feature generation | Validate feature pipeline |
| [test_new_features.py](#test_new_featurespy) | Testing | Test new feature implementations | Validate new features |
| [test_momentum_backtest.py](#test_momentum_backtestpy) | Testing | Backtest momentum strategy | Strategy validation |
| [test_gbdt_backtest.py](#test_gbdt_backtestpy) | Testing | Backtest GBDT strategy | Strategy validation |
| [test_nse_archives.py](#test_nse_archivespy) | Testing | Test NSE historical data | Validate NSE data source |
| [monitoring_queries.sql](#monitoring_queriessql) | Monitoring | Database monitoring queries | Track system health |
| [setup_prefect.sh](#setup_prefectsh-archived) | Archive | Old Prefect setup | Use deploy_flows.sh instead |
| [test_nse_data.py](#test_nse_datapy-archived) | Archive | Simple NSE test | Use test_nse_archives.py |
| [test_yahoo_data.py](#test_yahoo_datapy-archived) | Archive | Simple Yahoo test | Deprecated |

## Directory Structure

```
scripts/
├── README.md                          # This file
├── MIGRATION_GUIDE.md                 # Guide for path changes
│
├── setup/                             # Initial setup & troubleshooting
│   ├── quickstart.sh                  # Development environment setup
│   ├── verify_setup.sh                # Post-setup validation
│   ├── fix_issues.sh                  # Common issue fixes
│   ├── init_database.py               # Database initialization
│   ├── init_db.sql                    # Schema definition (kept at root)
│   └── run_migrations.py              # Apply migrations
│
├── production/                        # Daily/production operations
│   ├── deploy_flows.sh                # Deploy Prefect workflows
│   ├── manage_universe.py             # Stock universe management (kept at root)
│   ├── train_models.py                # Model training
│   └── generate_predictions.py        # Daily predictions
│
├── backfill/                          # Historical data backfilling
│   ├── README.md                      # Backfill documentation
│   ├── backfill_all_data.py          # Comprehensive backfill (RECOMMENDED)
│   ├── backfill_data.py              # Simple equity backfill
│   ├── backfill_cross_asset.py       # Cross-asset data
│   ├── backfill_fundamentals.py      # Fundamental metrics
│   ├── backfill_sentiment.py         # News sentiment
│   └── seed_sample_data.py           # Synthetic test data
│
├── tests/                             # Testing & validation
│   ├── README.md                      # Testing documentation
│   ├── integration/                   # End-to-end tests
│   │   ├── test_data_ingestion.py    # Data pipeline test
│   │   ├── test_ingestion.py         # Source validation
│   │   └── test_pipeline.py          # Full workflow test
│   ├── features/                      # Feature engineering tests
│   │   ├── test_features.py          # Feature validation
│   │   └── test_new_features.py      # New feature tests
│   ├── strategies/                    # Strategy backtests
│   │   ├── test_momentum_backtest.py # Momentum strategy
│   │   └── test_gbdt_backtest.py     # GBDT strategy
│   └── data_sources/                  # Data source tests
│       └── test_nse_archives.py      # NSE historical data
│
├── monitoring/                        # Operational monitoring
│   └── queries.sql                    # Database monitoring queries
│
└── archive/                           # Deprecated scripts
    ├── setup_prefect.sh               # Use deploy_flows.sh instead
    ├── test_nse_data.py               # Use test_nse_archives.py
    └── test_yahoo_data.py             # No longer needed
```

## Setup Scripts

### quickstart.sh
**Purpose**: Initialize the development environment and start all services.

**What it does**:
- Checks Docker and Docker Compose installation
- Creates `.env` file from template
- Creates data directories
- Starts all Docker services
- Validates service health

**Usage**:
```bash
bash scripts/setup/quickstart.sh
```

**When to use**: First-time setup or after a fresh clone.

**Prerequisites**: Docker and Docker Compose installed.

**Outputs**:
- All services running (API, database, Redis, MLflow, Jupyter)
- Service URLs displayed

---

### verify_setup.sh
**Purpose**: Validate that all services are running correctly.

**What it does**:
- Checks PostgreSQL connectivity
- Checks Redis connectivity
- Validates API endpoints
- Checks Prefect server
- Verifies database schema

**Usage**:
```bash
bash scripts/setup/verify_setup.sh
```

**When to use**: After running quickstart.sh or when troubleshooting.

**Prerequisites**: Services must be running (`docker-compose up -d`).

---

### fix_issues.sh
**Purpose**: Troubleshoot and fix common setup issues.

**What it does**:
- Restarts failed services
- Fixes permission issues
- Rebuilds containers if needed
- Clears caches
- Resets database connections

**Usage**:
```bash
bash scripts/setup/fix_issues.sh
```

**When to use**: When services fail to start or behave incorrectly.

---

### init_database.py
**Purpose**: Initialize database schema and create required tables.

**What it does**:
- Runs init_db.sql to create schema
- Creates all required tables
- Sets up TimescaleDB hypertables
- Initializes monitoring tables

**Usage**:
```bash
docker exec trading_worker python scripts/setup/init_database.py
```

**When to use**: First-time database setup.

**Prerequisites**: PostgreSQL service running.

**Note**: This script is idempotent (safe to run multiple times).

---

### init_db.sql
**Purpose**: Core database schema definition.

**What it contains**:
- Schema definitions (market_data, features, predictions, monitoring)
- Table structures
- Indexes and constraints
- TimescaleDB hypertable configurations

**Usage**: Referenced by init_database.py (not run directly).

**Location**: Kept at `scripts/init_db.sql` for backward compatibility.

---

### run_migrations.py
**Purpose**: Apply database migrations to update schema.

**What it does**:
- Reads migration files from `db/migrations/`
- Executes SQL migrations in order
- Tracks applied migrations
- Handles migration failures

**Usage**:
```bash
docker exec trading_worker python scripts/setup/run_migrations.py
```

**When to use**: After pulling new code that includes schema changes.

**Prerequisites**: Database initialized with init_database.py.

---

## Production Scripts

### deploy_flows.sh
**Purpose**: Deploy Prefect automated workflows.

**What it does**:
- Creates Prefect work pool
- Deploys daily health check flow (09:00 IST)
- Deploys daily data refresh flow (16:00 IST Mon-Fri)
- Deploys weekly model retrain flow (Monday 18:00 IST)
- Configures schedules and timezones

**Usage**:
```bash
docker exec trading_worker bash scripts/production/deploy_flows.sh
```

**When to use**: Initial Prefect setup or after modifying workflows.

**Prerequisites**:
- Prefect server running
- Workflows defined in `flows/` directory

**Outputs**:
- 3 deployed workflows visible in Prefect UI (http://localhost:4200)

---

### manage_universe.py
**Purpose**: Manage stock trading universes.

**What it does**:
- List configured universes
- Show symbols in each universe
- Sync universe to database
- Validate universe configuration
- Register index membership

**Usage**:
```bash
# List all universes
docker exec trading_worker python scripts/manage_universe.py list-universes

# Show symbols in standard trading universe
docker exec trading_worker python scripts/manage_universe.py list-symbols standard_trading

# Sync universe to database
docker exec trading_worker python scripts/manage_universe.py sync-to-db standard_trading

# Validate configuration
docker exec trading_worker python scripts/manage_universe.py validate standard_trading
```

**When to use**:
- Configure which stocks to trade
- Update universe membership
- Validate stock symbols

**Prerequisites**: Database initialized.

**Location**: Kept at `scripts/manage_universe.py` for convenience.

---

### train_models.py
**Purpose**: Train machine learning models on historical data.

**What it does**:
- Trains HMM regime detector (3-state: Bull/Bear/Neutral)
- Trains GBDT price forecaster
- Uses 6 months of historical data
- Saves models to `/app/models/saved/`

**Usage**:
```bash
docker exec trading_worker python scripts/production/train_models.py
```

**When to use**:
- Weekly model retraining
- After significant market changes
- After backfilling new data

**Prerequisites**:
- Historical data backfilled
- Features generated

**Outputs**:
- `hmm_regime_detector.pkl`
- `gbdt_forecaster.pkl`

**Duration**: ~5-10 minutes depending on data volume.

---

### generate_predictions.py
**Purpose**: Generate daily trading signals for the next day.

**What it does**:
- Loads latest features
- Detects current market regime
- Generates price forecasts using GBDT
- Selects top stocks to trade
- Saves predictions to database

**Usage**:
```bash
docker exec trading_worker python scripts/production/generate_predictions.py
```

**When to use**:
- Daily after market close
- Before generating positions for next day
- Automated via Prefect workflow

**Prerequisites**:
- Models trained
- Latest data available
- Features generated

**Outputs**:
- Predictions in `predictions.forecast_5day` table
- Trading signals

---

## Backfill Scripts

### backfill_all_data.py (RECOMMENDED)
**Purpose**: Comprehensive historical data backfill for all data types.

**What it does**:
- Backfills equity OHLCV (6 months from NSE + Yahoo fallback)
- Backfills cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)
- Backfills fundamentals (P/E, ROE, profit margins, etc.)
- Backfills news sentiment (last 30 days)

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

**When to use**:
- Initial system setup
- After adding new stocks to universe
- Periodic historical refresh

**Prerequisites**:
- Database initialized
- Migrations applied

**Duration**: ~30-60 minutes for 6 months of data.

**Data Volume**:
- ~50-100 stocks
- ~180 days per stock
- Cross-asset indicators
- Fundamental metrics
- News sentiment

---

### backfill_data.py
**Purpose**: Simple equity OHLCV backfill only.

**What it does**:
- Backfills equity OHLCV from NSE
- Yahoo Finance fallback if NSE fails
- Simpler and faster than backfill_all_data.py

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_data.py
```

**When to use**: Quick equity data refresh without cross-asset/fundamentals.

**Duration**: ~15-20 minutes.

---

### backfill_cross_asset.py
**Purpose**: Backfill cross-asset macro indicators.

**What it does**:
- Nifty 50 index
- USD/INR forex rate
- India VIX volatility
- Gold prices
- Crude oil prices
- S&P 500 index

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_cross_asset.py
```

**When to use**: Load macro indicators for feature engineering.

---

### backfill_fundamentals.py
**Purpose**: Backfill fundamental metrics from Screener.in.

**What it does**:
- P/E ratio
- ROE, ROA
- Debt-to-equity
- Profit margins
- Earnings growth

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_fundamentals.py
```

**When to use**: Load fundamental data for value-based features.

---

### backfill_sentiment.py
**Purpose**: Backfill news sentiment from Economic Times.

**What it does**:
- Fetches news articles for each stock
- Computes sentiment scores
- Loads last 30 days by default

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/backfill_sentiment.py
```

**When to use**: Load sentiment signals for news-based features.

---

### seed_sample_data.py
**Purpose**: Generate synthetic test data for development.

**What it does**:
- Creates realistic synthetic OHLCV data
- Useful for testing without real market data
- Faster than real backfill

**Usage**:
```bash
docker exec trading_worker python scripts/backfill/seed_sample_data.py
```

**When to use**:
- Development testing
- Feature development
- CI/CD pipelines

---

## Testing Scripts

### test_data_ingestion.py
**Purpose**: Test the complete data ingestion pipeline.

**What it does**:
- Tests NSE data fetching
- Tests Yahoo Finance fallback
- Validates data quality
- Checks database storage

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_data_ingestion.py
```

**When to use**: Validate data ingestion after changes.

---

### test_ingestion.py
**Purpose**: Test individual data source connectivity.

**What it does**:
- Tests NSE API endpoints
- Tests Yahoo Finance API
- Validates response formats

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_ingestion.py
```

**When to use**: Debug data source issues.

---

### test_pipeline.py
**Purpose**: End-to-end pipeline test from data to predictions.

**What it does**:
- Loads sample data
- Generates features
- Trains models
- Generates predictions
- Validates entire workflow

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_pipeline.py
```

**When to use**: Validate entire system after major changes.

**Duration**: ~10-15 minutes.

---

### test_features.py
**Purpose**: Test feature generation pipeline.

**What it does**:
- Tests technical feature calculation
- Tests cross-asset features
- Tests fundamental features
- Tests sentiment features
- Validates feature quality

**Usage**:
```bash
docker exec trading_worker python scripts/tests/features/test_features.py
```

**When to use**: After modifying feature engineering code.

---

### test_new_features.py
**Purpose**: Test newly implemented features.

**What it does**:
- Tests latest feature additions
- Validates new feature calculations
- Checks for NaN/Inf values

**Usage**:
```bash
docker exec trading_worker python scripts/tests/features/test_new_features.py
```

**When to use**: After adding new features to the pipeline.

---

### test_momentum_backtest.py
**Purpose**: Backtest momentum trading strategy.

**What it does**:
- Simulates momentum strategy on historical data
- Calculates returns, Sharpe ratio, max drawdown
- Compares to buy-and-hold benchmark

**Usage**:
```bash
docker exec trading_worker python scripts/tests/strategies/test_momentum_backtest.py
```

**When to use**: Validate momentum strategy performance.

---

### test_gbdt_backtest.py
**Purpose**: Backtest GBDT ML trading strategy.

**What it does**:
- Simulates GBDT predictions on historical data
- Calculates strategy metrics
- Validates model performance

**Usage**:
```bash
docker exec trading_worker python scripts/tests/strategies/test_gbdt_backtest.py
```

**When to use**: Validate GBDT model before deployment.

---

### test_nse_archives.py
**Purpose**: Test NSE historical data archives.

**What it does**:
- Tests NSE bhavcopy download
- Validates archive format
- Checks data completeness

**Usage**:
```bash
docker exec trading_worker python scripts/tests/data_sources/test_nse_archives.py
```

**When to use**: Validate NSE data source reliability.

---

## Monitoring Scripts

### monitoring_queries.sql
**Purpose**: SQL queries for operational monitoring.

**What it contains**:
- Workflow run history
- Task execution status
- Alert tracking
- Data freshness checks
- System health metrics

**Usage**:
```bash
docker exec trading_postgres psql -U trader -d trading_system -f scripts/monitoring/queries.sql
```

**When to use**: Monitor system health and workflow execution.

---

## Archived Scripts

### setup_prefect.sh (ARCHIVED)
**Replacement**: Use `scripts/production/deploy_flows.sh` instead.

**Reason**: deploy_flows.sh is simpler and production-focused.

**Location**: `scripts/archive/setup_prefect.sh`

---

### test_nse_data.py (ARCHIVED)
**Replacement**: Use `scripts/tests/data_sources/test_nse_archives.py` instead.

**Reason**: test_nse_archives.py is more comprehensive.

**Location**: `scripts/archive/test_nse_data.py`

---

### test_yahoo_data.py (ARCHIVED)
**Reason**: Simple test no longer needed (covered by integration tests).

**Location**: `scripts/archive/test_yahoo_data.py`

---

## Common Workflows

### Initial System Setup

```bash
# 1. Start services
bash scripts/setup/quickstart.sh

# 2. Verify setup
bash scripts/setup/verify_setup.sh

# 3. Initialize database
docker exec trading_worker python scripts/setup/init_database.py

# 4. Run migrations
docker exec trading_worker python scripts/setup/run_migrations.py

# 5. Configure universe
docker exec trading_worker python scripts/manage_universe.py sync-to-db standard_trading

# 6. Backfill historical data (30-60 minutes)
docker exec trading_worker python scripts/backfill/backfill_all_data.py

# 7. Train models (5-10 minutes)
docker exec trading_worker python scripts/production/train_models.py

# 8. Deploy automated workflows
docker exec trading_worker bash scripts/production/deploy_flows.sh
```

---

### Daily Operations (Automated via Prefect)

```bash
# Morning: Health check (automated at 09:00 IST)
# - Database connectivity
# - Data freshness
# - Disk space

# Afternoon: Data refresh (automated at 16:00 IST Mon-Fri)
# - Fetch latest OHLCV
# - Update cross-asset data
# - Generate features

# Evening: Predictions (manual or automated)
docker exec trading_worker python scripts/production/generate_predictions.py
```

---

### Weekly Model Retraining (Automated)

```bash
# Monday 18:00 IST (automated via Prefect)
# 1. Generate fresh features
# 2. Train models
# 3. Manual approval gate in Prefect UI
# 4. Deploy approved models
```

---

### Troubleshooting

```bash
# 1. Services not starting
bash scripts/setup/fix_issues.sh

# 2. Verify system health
bash scripts/setup/verify_setup.sh

# 3. Test data sources
docker exec trading_worker python scripts/tests/integration/test_ingestion.py

# 4. Check database
docker exec trading_postgres psql -U trader -d trading_system

# 5. View Prefect workflows
# Open http://localhost:4200

# 6. Check logs
docker-compose logs -f worker
```

---

## Environment Variables

Key environment variables used by scripts:

- `DATABASE_URL`: PostgreSQL connection string
- `PREFECT_API_URL`: Prefect server URL (http://prefect-server:4200/api)
- `PYTHONPATH`: Python module search path (/app:/app/lib)

These are configured in `docker-compose.dev.yml` and `.env`.

---

## File Locations

- **Models**: `/app/models/saved/` (inside container)
- **Data**: `/app/data/` (mounted volume)
- **Logs**: `/app/logs/` (mounted volume)
- **Migrations**: `/app/db/migrations/`
- **Flows**: `/app/flows/`

---

## Getting Help

1. Check script-specific documentation in this README
2. Run script with `--help` flag (where available)
3. Check [PREFECT_SETUP.md](../PREFECT_SETUP.md) for workflow details
4. Check [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) for common issues
5. Review Prefect UI logs at http://localhost:4200

---

## Contributing

When adding new scripts:

1. Place in appropriate subdirectory (setup/, production/, backfill/, tests/)
2. Add standardized header (see existing scripts)
3. Document in this README
4. Update MIGRATION_GUIDE.md if changing paths
5. Add to appropriate workflow if automated

---

## Notes

- Scripts are designed to be idempotent (safe to run multiple times)
- All scripts log to stdout (captured by Docker)
- Database operations use transactions (rollback on failure)
- Prefect workflows include retry logic and error handling
- Use `docker exec trading_worker` prefix for scripts inside container
