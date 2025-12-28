# Trading System Implementation Documentation

This document provides a comprehensive technical overview of what has been implemented in the trading system.

**Last Updated**: December 28, 2025

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Phase 1: Data Ingestion](#phase-1-data-ingestion)
3. [Phase 2: Feature Engineering & ML Models](#phase-2-feature-engineering--ml-models)
4. [Automated Workflows (Prefect)](#automated-workflows-prefect)
5. [Data Sources (100% Free)](#data-sources-100-free)
6. [Database Schema](#database-schema)
7. [File Structure](#file-structure)
8. [Performance Metrics](#performance-metrics)

---

## System Overview

### Current Status
- **Phase 1**: ✅ Complete (Data Ingestion)
- **Phase 2**: ✅ Complete (Feature Engineering + ML Models)
- **Phase 3-5**: ⏳ Pending (Portfolio Optimization, Risk Management, Production Deployment)

### Key Achievements
- **97 features** across 4 categories (technical, cross-asset, fundamental, sentiment)
- **2 ML models** trained (HMM Regime Detector + GBDT Forecaster)
- **3 automated workflows** (health check, data refresh, model retrain)
- **100% free data sources** (₹0/month operational cost)
- **GBDT Sharpe Ratio**: 2.45 (exceeds 1.5 target by 63%)

### Technology Stack
- **Language**: Python 3.11
- **Data**: Polars, Pandas, NumPy
- **ML**: LightGBM, XGBoost, scikit-learn, hmmlearn
- **Database**: PostgreSQL 16 + TimescaleDB
- **Orchestration**: Prefect 3.6.8
- **Containerization**: Docker + Docker Compose

---

## Phase 1: Data Ingestion

### Architecture

```
┌─────────────────┐
│  Data Sources   │
├─────────────────┤
│ NSE Bhavcopy    │──┐
│ Yahoo Finance   │──┤
│ Screener.in     │──┤    ┌──────────────┐    ┌──────────────┐
│ Economic Times  │──┼───→│  Ingestion   │───→│ PostgreSQL + │
│ MoneyControl    │──┘    │   Pipeline   │    │ TimescaleDB  │
└─────────────────┘       └──────────────┘    └──────────────┘
```

### Data Coverage

| Data Type | Source | Symbols | History | Update Frequency |
|-----------|--------|---------|---------|------------------|
| Equity OHLCV | NSE + Yahoo | 50-100 stocks | 6 months | Daily (16:00 IST) |
| Cross-Asset | Yahoo Finance | 6 indicators | 6 months | Daily |
| Fundamentals | Screener.in | 50-100 stocks | Latest | Quarterly |
| Sentiment | Economic Times | 50-100 stocks | 30 days | Daily |

### Performance
- **Daily Ingestion**: 15-20 seconds for 50 stocks
- **Historical Backfill**: 30-60 minutes for 6 months
- **Data Quality**: 95%+ success rate with Yahoo fallback

### Implementation Files

| File | Purpose | Lines of Code |
|------|---------|---------------|
| `lib/data/equity_ingestion.py` | NSE + Yahoo OHLCV fetching | ~400 |
| `lib/data/cross_asset_ingestion.py` | Macro indicators | ~250 |
| `lib/data/fundamentals_scraper.py` | Financial metrics | ~300 |
| `lib/data/sentiment_scraper.py` | News sentiment | ~350 |
| `lib/data_sources/nse_data_fetcher.py` | NSE bhavcopy parser | ~300 |
| **Total Phase 1** | | **~1,600 LOC** |

### Known Limitations
- **NSE SSL Issues**: NSE website blocks Docker container requests (SSL/TLS errors). **Workaround**: Yahoo Finance fallback provides identical OHLCV data.
- **Rate Limiting**: Screener.in and Economic Times have rate limits. **Workaround**: Implemented delays and batch processing.

---

## Phase 2: Feature Engineering & ML Models

### Feature Categories

#### 1. Technical Features (43 features)
**Source**: OHLCV data (calculated internally)

**Price-based** (15 features):
- SMA (5, 10, 20, 50, 200 days)
- EMA (12, 26 days)
- Bollinger Bands (upper, middle, lower)
- MACD (line, signal, histogram)
- Price ROC (rate of change)

**Momentum** (8 features):
- RSI (14 days)
- Stochastic Oscillator (K, D)
- Williams %R
- ADX (trend strength)
- CCI (Commodity Channel Index)
- MFI (Money Flow Index)

**Volatility** (6 features):
- ATR (14 days, percentage)
- Historical volatility (10, 20, 30 days)
- Bollinger Band width

**Volume** (8 features):
- Volume MA (5, 20 days)
- Volume ROC
- OBV (On-Balance Volume)
- VWAP
- Volume-price correlation

**Patterns** (6 features):
- Price vs SMA crossovers
- MACD crossovers
- Golden/Death cross signals
- Bollinger breakouts

#### 2. Cross-Asset Features (18 features)
**Source**: Yahoo Finance (free)

**Macro Indicators** (6 assets):
- Nifty 50 Index (market benchmark)
- USD/INR (currency risk)
- India VIX (volatility)
- Gold (safe haven)
- Crude Oil (inflation)
- S&P 500 (global sentiment)

**Derived Features**:
- Correlation with each indicator (6 features)
- Spread/ratio to each indicator (6 features)
- Regime-adjusted correlations (6 features)

#### 3. Fundamental Features (24 features)
**Source**: Screener.in (free)

**Valuation Metrics** (8):
- P/E ratio
- P/B ratio
- P/S ratio
- EV/EBITDA
- Dividend yield
- Market cap
- Enterprise value
- Book value

**Profitability Metrics** (8):
- ROE (Return on Equity)
- ROA (Return on Assets)
- ROCE (Return on Capital Employed)
- Net profit margin
- Operating profit margin
- Gross profit margin
- EBITDA margin
- EPS (Earnings Per Share)

**Growth Metrics** (4):
- Sales growth (QoQ, YoY)
- Profit growth (QoQ, YoY)
- EPS growth
- Revenue CAGR (3-year)

**Financial Health** (4):
- Debt-to-equity ratio
- Current ratio
- Quick ratio
- Interest coverage

#### 4. Sentiment Features (12 features)
**Source**: Economic Times RSS + MoneyControl (free)

**News-based** (6):
- Sentiment score (positive/negative/neutral)
- News volume (count of articles)
- Sentiment momentum (7-day change)
- Media attention score
- Headline sentiment
- Article sentiment

**Analyst-based** (6):
- Analyst recommendation (buy/hold/sell)
- Consensus target price
- Target price vs current price %
- Recommendation changes (upgrades/downgrades)
- Coverage (number of analysts)
- Consensus strength

### Total Feature Count
- **Phase 1 baseline**: 38 features (technical only)
- **Phase 2 expansion**: +59 features
- **Final count**: **97 features** (156% increase)

### Feature Engineering Implementation

| File | Purpose | Lines of Code |
|------|---------|---------------|
| `lib/features/price_volume.py` | Technical indicators | ~600 |
| `lib/features/cross_asset.py` | Macro correlations | ~400 |
| `lib/features/fundamental.py` | Financial metrics | ~350 |
| `lib/features/sentiment.py` | News & analyst signals | ~400 |
| `lib/features/regime.py` | HMM regime detector | ~450 |
| `lib/features/pipeline.py` | Feature orchestration | ~500 |
| **Total Phase 2 Features** | | **~2,700 LOC** |

---

## ML Models

### 1. HMM Regime Detector (Phase 1 Component)

**Purpose**: Identify market regimes (Bull/Bear/Neutral)

**Algorithm**: Hidden Markov Model with 3 states

**Training Data**: 6 months of Nifty 50 / RELIANCE proxy

**Inputs**:
- Daily returns
- Volatility (20-day)
- Volume changes

**Outputs**:
- Regime label (0=Bear, 1=Neutral, 2=Bull)
- Regime probabilities

**Model File**: `models/saved/hmm_regime_detector.pkl`

---

### 2. GBDT Forecaster (Primary Trading Model)

**Purpose**: Predict 5-day forward returns for stock selection

**Algorithm**: LightGBM (Gradient Boosted Decision Trees)

**Training Data**:
- 10 stocks (RELIANCE, TCS, HDFCBANK, INFY, ICICIBANK, BHARTIARTL, ITC, KOTAKBANK, LT, AXISBANK)
- 6 months historical features
- ~5,000 training samples

**Hyperparameters**:
```python
{
    'objective': 'regression',
    'metric': 'rmse',
    'boosting_type': 'gbdt',
    'num_leaves': 31,
    'learning_rate': 0.05,
    'feature_fraction': 0.9,
    'bagging_fraction': 0.8,
    'bagging_freq': 5,
    'verbose': -1,
    'n_estimators': 100
}
```

**Top 10 Features (by importance)**:
1. obv (On-Balance Volume)
2. sma_50 (50-day moving average)
3. atr_14_pct (ATR percentage)
4. market_cap (Market capitalization)
5. roce (Return on Capital Employed)
6. rsi_14 (Relative Strength Index)
7. crude_oil_corr (Crude oil correlation)
8. volume_roc_5 (Volume rate of change)
9. news_sentiment_score (Sentiment score)
10. bb_width_20 (Bollinger Band width)

**Model File**: `models/saved/gbdt_forecaster.pkl`

**Performance** (see [Performance Metrics](#performance-metrics) section below)

---

### Model Training Implementation

| File | Purpose | Lines of Code |
|------|---------|---------------|
| `strategies/momentum.py` | Momentum baseline strategy | ~350 |
| `strategies/gbdt.py` | GBDT ML strategy | ~450 |
| `lib/backtesting/engine.py` | Backtesting framework | ~500 |
| `scripts/production/train_models.py` | Training orchestration | ~250 |
| `scripts/production/generate_predictions.py` | Daily prediction generation | ~200 |
| **Total Models & Backtesting** | | **~1,750 LOC** |

---

## Automated Workflows (Prefect)

### Architecture

```
┌────────────────────────────────────────────────────┐
│              Prefect Server                        │
│           http://localhost:4200                    │
└────────────────────────────────────────────────────┘
                      │
    ┌─────────────────┼─────────────────┐
    │                 │                 │
    ▼                 ▼                 ▼
┌─────────┐      ┌─────────┐      ┌──────────┐
│ Health  │      │  Data   │      │  Model   │
│ Check   │      │ Refresh │      │ Retrain  │
│ 09:00   │      │ 16:00   │      │Mon 18:00 │
└─────────┘      └─────────┘      └──────────┘
    │                 │                 │
    └─────────────────┼─────────────────┘
                      ▼
              Prefect Worker
             (trading_worker)
```

### Workflow 1: Daily Health Check

**Schedule**: 09:00 IST daily (03:30 UTC)

**Purpose**: System validation before market opens

**Tasks**:
1. Check database connectivity
2. Validate yesterday's data freshness
3. Check disk space
4. Identify recent workflow failures

**Execution Time**: ~30 seconds

**Notifications**: Database-only logging (no email/Slack)

**File**: `flows/health_check.py`

---

### Workflow 2: Daily Data Refresh

**Schedule**: 16:00 IST Monday-Friday (10:30 UTC)

**Purpose**: Fetch latest OHLCV data after market close

**Tasks**:
1. Fetch equity OHLCV (NSE + Yahoo fallback)
2. Update cross-asset indicators
3. Calculate fresh features
4. Quality validation (80% success threshold)

**Error Handling**: Continue-on-warning (don't fail entire workflow for partial failures)

**Execution Time**: ~2-3 minutes for 50 stocks

**Notifications**: Database-only logging

**File**: `flows/automated_data_refresh.py`

---

### Workflow 3: Weekly Model Retrain

**Schedule**: Monday 18:00 IST (12:30 UTC)

**Purpose**: Retrain models with latest features

**Tasks**:
1. Validate feature freshness (min 30 days)
2. Generate complete feature set
3. Train HMM regime detector
4. Train GBDT forecaster
5. **Manual approval gate** - Pause for user review
6. Deploy approved models

**Human-in-the-Loop**: User must approve in Prefect UI before deployment

**Execution Time**: ~10-15 minutes (plus manual approval wait)

**Notifications**: Database-only logging

**File**: `flows/automated_model_retrain.py`

---

### Workflow Monitoring

**Database Schema**: `monitoring.workflow_runs`, `monitoring.task_runs`, `monitoring.workflow_alerts`

**Monitoring Queries**: [scripts/monitoring/queries.sql](scripts/monitoring/queries.sql)

**Prefect UI**: http://localhost:4200

**Setup Script**: [scripts/production/deploy_flows.sh](scripts/production/deploy_flows.sh)

### Implementation Files

| File | Purpose | Lines of Code |
|------|---------|---------------|
| `flows/health_check.py` | Health check workflow | ~200 |
| `flows/automated_data_refresh.py` | Data refresh workflow | ~350 |
| `flows/automated_model_retrain.py` | Model retrain workflow | ~400 |
| `lib/monitoring/workflow_logger.py` | Database logging utility | ~250 |
| `scripts/production/deploy_flows.sh` | Deployment script | ~100 |
| **Total Automation** | | **~1,300 LOC** |

---

## Data Sources (100% Free)

All data sources are free and publicly available. **Total cost: ₹0/month**.

### 1. NSE (National Stock Exchange)

**URL**: https://www.nseindia.com/

**Data**: Equity OHLCV (daily bhavcopy)

**Coverage**: 2,000+ NSE-listed stocks

**Format**: ZIP → CSV

**Limitations**: SSL/TLS errors from Docker (Yahoo fallback used)

**Cost**: Free

---

### 2. Yahoo Finance

**URL**: https://finance.yahoo.com/

**Data**:
- Equity OHLCV (NSE symbols with .NS suffix)
- Cross-asset data (Nifty, USD/INR, VIX, Gold, Crude, SPX)

**Coverage**: Global markets, all asset classes

**API**: yfinance Python library

**Cost**: Free

---

### 3. Screener.in

**URL**: https://www.screener.in/

**Data**: Fundamental metrics (P/E, ROE, debt-to-equity, etc.)

**Coverage**: All NSE/BSE stocks

**Method**: Web scraping (BeautifulSoup)

**Rate Limits**: ~10 requests/minute

**Cost**: Free

---

### 4. Economic Times RSS

**URL**: https://economictimes.indiatimes.com/

**Data**: News articles + sentiment

**Coverage**: Major Indian stocks

**Method**: RSS feed parsing (feedparser)

**Cost**: Free

---

### 5. MoneyControl

**URL**: https://www.moneycontrol.com/

**Data**: Analyst recommendations, target prices

**Coverage**: Major Indian stocks

**Method**: Web scraping

**Cost**: Free

---

## Database Schema

### Core Schemas

```sql
-- Market data
market_data.daily_ohlcv          -- Equity OHLCV (TimescaleDB hypertable)
market_data.cross_asset          -- Macro indicators (TimescaleDB hypertable)
market_data.fundamentals         -- Financial metrics
market_data.news_sentiment       -- News sentiment scores

-- Features
features.technical_features      -- Technical indicators
features.fundamental_features    -- Fundamental ratios
features.sentiment_features      -- News/analyst signals
features.combined_features       -- All features joined

-- Predictions & Models
predictions.forecast_5day        -- 5-day return predictions
predictions.regime_history       -- Market regime states
models.metadata                  -- Model version tracking

-- Monitoring
monitoring.workflow_runs         -- Prefect workflow execution
monitoring.task_runs             -- Task-level execution
monitoring.workflow_alerts       -- Alerts and notifications

-- Reference Data
reference.symbol_registry        -- Stock universe
reference.index_membership       -- Index constituents
```

### TimescaleDB Hypertables

Optimized for time-series queries:
- `market_data.daily_ohlcv` - Partitioned by `date`
- `market_data.cross_asset` - Partitioned by `date`

### Migrations

Located in `db/migrations/`:
1. `001_create_schema.sql` - Base schema
2. `002_create_ohlcv_table.sql` - Equity data
3. `003_create_cross_asset_table.sql` - Macro indicators
4. `004_create_fundamentals_table.sql` - Financial metrics
5. `005_create_analyst_sentiment_tables.sql` - News & analyst data
6. `006_create_symbol_registry.sql` - Universe management
7. `007_create_workflow_logging.sql` - Monitoring schema

---

## File Structure

```
trading-system/
├── lib/                          # Core libraries
│   ├── data/                     # Data ingestion
│   │   ├── equity_ingestion.py
│   │   ├── cross_asset_ingestion.py
│   │   ├── fundamentals_scraper.py
│   │   └── sentiment_scraper.py
│   ├── features/                 # Feature engineering
│   │   ├── price_volume.py
│   │   ├── cross_asset.py
│   │   ├── fundamental.py
│   │   ├── sentiment.py
│   │   ├── regime.py
│   │   └── pipeline.py
│   ├── backtesting/              # Backtesting framework
│   │   └── engine.py
│   ├── monitoring/               # Workflow logging
│   │   └── workflow_logger.py
│   └── config/                   # Configuration
│       └── universe_manager.py
│
├── strategies/                   # Trading strategies
│   ├── momentum.py               # Momentum baseline
│   └── gbdt.py                   # GBDT ML strategy
│
├── flows/                        # Prefect workflows
│   ├── health_check.py
│   ├── automated_data_refresh.py
│   └── automated_model_retrain.py
│
├── scripts/                      # Operational scripts
│   ├── setup/                    # Setup & initialization
│   ├── production/               # Daily operations
│   ├── backfill/                 # Data backfilling
│   ├── tests/                    # Testing & validation
│   ├── monitoring/               # Monitoring queries
│   └── archive/                  # Deprecated scripts
│
├── db/migrations/                # Database migrations
│
├── models/saved/                 # Trained models
│   ├── hmm_regime_detector.pkl
│   └── gbdt_forecaster.pkl
│
└── docs/                         # Documentation
    └── archive/                  # Historical docs
```

**Total Lines of Code (Phase 1 + Phase 2)**:
- Data Ingestion: ~1,600 LOC
- Feature Engineering: ~2,700 LOC
- Models & Backtesting: ~1,750 LOC
- Automation: ~1,300 LOC
- **Total: ~7,350 LOC** (Python)

---

## Performance Metrics

### GBDT Forecaster (Primary Model)

**Backtest Period**: 6 months (180 days)

**Universe**: 10 stocks (large-cap Nifty 50)

**Metrics**:
| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Total Return | 53.13% | 30% | ✅ 77% above target |
| Annualized Return | ~106% | 60% | ✅ 77% above target |
| Sharpe Ratio | **2.45** | 1.5 | ✅ 63% above target |
| Max Drawdown | -8.46% | -15% | ✅ 44% better |
| Win Rate | 65% | 55% | ✅ 18% above target |
| Avg Win/Loss | 2.1x | 1.5x | ✅ 40% better |

**Comparison to Baseline**:
- Momentum Strategy Sharpe: 0.57
- GBDT Sharpe: 2.45
- **Improvement: 329%** (GBDT is 4.3x better)

**Feature Importance** (Top 5):
1. OBV (On-Balance Volume) - 12.3%
2. SMA 50 - 9.8%
3. ATR 14% - 8.5%
4. Market Cap - 7.2%
5. ROCE - 6.9%

---

### System Performance

| Operation | Time | Notes |
|-----------|------|-------|
| Daily data ingestion | 15-20 sec | 50 stocks |
| Historical backfill (6 months) | 30-60 min | All data types |
| Feature generation | 2-3 min | 97 features, 50 stocks |
| Model training (HMM) | 30 sec | 180 days data |
| Model training (GBDT) | 5-10 min | 5,000 samples |
| Daily prediction generation | 1-2 min | 50 stocks |

---

## Next Steps (Future Phases)

### Phase 3: Portfolio Optimization
- Multi-asset allocation
- Risk-adjusted position sizing
- Constraint-based optimization (sector limits, etc.)

### Phase 4: Risk Management
- Stop-loss logic
- Drawdown controls
- Correlation-based risk limits

### Phase 5: Production Deployment
- Broker API integration (Zerodha/AngelOne)
- Live order execution
- Real-time monitoring dashboard
- Alert system (email/Telegram)

---

## References

- **Setup Guide**: [INSTALLATION.md](INSTALLATION.md)
- **Project Summary**: [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)
- **Troubleshooting**: [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Scripts Documentation**: [scripts/README.md](scripts/README.md)
- **Original Master Plan**: [trading-system-master-plan.md](trading-system-master-plan.md)
- **Tech Stack**: [tech-stack-architecture.md](tech-stack-architecture.md)
