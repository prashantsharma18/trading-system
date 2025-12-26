# Trading System Implementation Guide

This document provides step-by-step instructions for implementing the institutional-grade trading system.

## Progress Tracker

### ✅ Completed
- [x] Project structure setup
- [x] Docker Compose configurations (dev + prod)
- [x] PostgreSQL + TimescaleDB schema
- [x] Core library modules (config, database)
- [x] Environment configuration
- [x] Git setup

### 🔄 In Progress
- [ ] Data ingestion pipeline
- [ ] Core Python library modules

### 📋 To Do
- [ ] V1 Strategies implementation
- [ ] V2 Enhancements
- [ ] API and Dashboard
- [ ] Testing and deployment

---

## Phase 1: Foundation & Data (Weeks 1-4)

### Step 1: Setup Development Environment

```bash
# 1. Clone/navigate to project directory
cd trading-system

# 2. Copy environment template
cp .env.example .env

# 3. Edit .env file with your settings
nano .env  # or use your preferred editor

# 4. Start services
docker-compose -f docker-compose.dev.yml up -d

# 5. Verify services are running
docker-compose ps

# 6. Check database initialization
docker-compose logs postgres | grep "database system is ready"

# 7. Access services
# - API Documentation: http://localhost:8000/docs
# - Dashboard: http://localhost:8501
# - Grafana: http://localhost:3000 (admin/admin)
# - MLflow: http://localhost:5000
# - Jupyter: http://localhost:8888
```

### Step 2: Install Python Dependencies

Create `requirements.txt` for each service:

**api/requirements.txt:**
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.4.2
pydantic-settings==2.0.3
sqlalchemy==2.0.22
psycopg2-binary==2.9.9
redis==5.0.1
python-multipart==0.0.6
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
prometheus-client==0.18.0
structlog==23.2.0
```

**worker/requirements.txt:**
```
prefect==2.14.4
polars==0.19.12
pandas==2.1.3
numpy==1.26.2
lightgbm==4.1.0
xgboost==2.0.1
scikit-learn==1.3.2
hmmlearn==0.3.0
statsmodels==0.14.0
yfinance==0.2.31
beautifulsoup4==4.12.2
requests==2.31.0
mlflow==2.8.1
sqlalchemy==2.0.22
psycopg2-binary==2.9.9
redis==5.0.1
pytz==2023.3
structlog==23.2.0
```

**lib/requirements.txt** (shared):
```
sqlalchemy==2.0.22
psycopg2-binary==2.9.9
redis==5.0.1
pydantic==2.4.2
pydantic-settings==2.0.3
polars==0.19.12
pandas==2.1.3
numpy==1.26.2
structlog==23.2.0
pytz==2023.3
```

### Step 3: Implement Data Ingestion

**Priority Data Sources (Free):**

1. **NSE Bhav Copy** - Daily OHLCV
   - Source: https://www.nseindia.com/all-reports-derivatives
   - File: `lib/data/nse_ingestion.py`
   - Frequency: Daily at 6 PM

2. **Yahoo Finance** - Cross-asset data (USD/INR, Crude, Gold)
   - Library: `yfinance`
   - File: `lib/data/yahoo_ingestion.py`
   - Frequency: Daily

3. **NSE Options Chain** - For VRP strategy
   - Source: https://www.nseindia.com/api/option-chain
   - File: `lib/data/options_ingestion.py`
   - Frequency: Daily at market close

4. **Screener.in** - Fundamentals (web scraping)
   - Source: https://www.screener.in
   - File: `lib/data/fundamentals_scraper.py`
   - Frequency: Quarterly

### Step 4: Feature Engineering

Implement point-in-time correct feature engineering:

**Files to create:**
- `lib/features/price_volume.py` - Technical indicators
- `lib/features/fundamentals.py` - Fundamental ratios
- `lib/features/cross_asset.py` - Cross-asset signals
- `lib/features/sentiment.py` - News sentiment using FinBERT
- `lib/features/pipeline.py` - Orchestrate feature generation

**Key principles:**
- Never use future data
- Handle corporate actions (splits, bonuses)
- Survivorship bias correction
- Data validation

---

## Phase 2: Core Strategies & Backtesting (Weeks 5-12)

### V1 Strategies to Implement

#### Week 5-6: Basic Strategies

1. **Cross-Sectional Momentum** (`strategies/momentum.py`)
   ```python
   # Pseudo-code
   - Calculate 6-month returns for all stocks
   - Rank stocks
   - Buy top 20%, avoid bottom 20%
   - Rebalance monthly
   ```

2. **Earnings Surprise Momentum** (`strategies/earnings_surprise.py`)
   ```python
   # Pseudo-code
   - Monitor earnings announcements
   - If EPS/Revenue beats > 5%:
       - Enter position within 3 days
       - Hold for 20-30 days
   ```

3. **Analyst Revisions** (`strategies/analyst_revisions.py`)
   ```python
   # Pseudo-code
   - Track weekly consensus changes
   - If upward revision > 10%:
       - Buy signal
   - Hold 30-45 days
   ```

#### Week 7-8: ML Strategy (CRITICAL)

4. **GBDT Multi-Horizon Forecaster** (`strategies/gbdt_forecaster.py`)
   ```python
   # This is the CORE ML engine
   - Features: 300+ price/volume/fundamental/sentiment features
   - Targets: 5-day, 30-day, 60-day forward returns
   - Model: LightGBM with walk-forward validation
   - IC monitoring: Track weekly
   - Auto-retrain: Quarterly or when IC drops
   ```

   **Sub-components:**
   - `lib/models/gbdt.py` - Model training/prediction
   - `lib/models/features.py` - Feature engineering
   - `lib/models/validation.py` - Walk-forward CV

#### Week 9-10: Advanced Strategies

5. **Statistical Arbitrage** (`strategies/stat_arb.py`)
   ```python
   # PCA + Mean Reversion
   - Run PCA on stock returns → 5 factors
   - Calculate residuals
   - Trade when residual > 2σ
   - Mean-reversion half-life: 10-20 days
   ```

6. **Multi-Factor** (`strategies/multi_factor.py`)
   ```python
   # Quality + Value + Momentum
   - Score stocks on each factor
   - Combine with equal weights
   - Monthly rebalance
   ```

7. **Volatility Breakout** (`strategies/volatility_breakout.py`)
   ```python
   # Low volatility compression → expansion
   - Identify ATR at 6-month lows
   - Wait for breakout + volume surge
   - Enter with tight stops
   ```

#### Week 11: Signal Processing

8. **Entry Filters** (`lib/signals/filters.py`)
   - Price position filter (not at 52-week high)
   - Momentum maturity filter (trend age)
   - Catalyst timing filter
   - Risk-reward asymmetry
   - Relative opportunity ranking

#### Week 12: Portfolio Construction

9. **Mean-Variance Optimization** (`lib/portfolio/mean_variance.py`)
   ```python
   # Markowitz optimization
   - Objective: Maximize Sharpe
   - Constraints:
       - Max 10% per stock
       - Max 30% per sector
       - Portfolio beta 0.8-1.2
       - Max 40 positions
   - Solver: CVXPY
   ```

10. **Position Sizing** (`lib/portfolio/sizing.py`)
    ```python
    # Fractional Kelly Criterion (0.25x)
    - Base size from Kelly formula
    - Adjustments:
        - Volatility scaling
        - Entry filter multipliers
        - Regime adjustment
    ```

---

## Phase 3: Advanced Features (Weeks 13-18)

### V2 Enhancements

#### Week 13-14: New Strategies

1. **VRP Harvesting** (`strategies/vrp_harvesting.py`)
2. **Factor Timing** (`strategies/factor_timing.py`)
3. **Liquidity Provision** (`strategies/liquidity_provision.py`) - Optional

#### Week 15: Ensemble Regime Detection

**Models to implement:**
- HSMM (Hidden Semi-Markov Model)
- DLM (Dynamic Linear Model)
- Hierarchical Clustering
- GARCH Volatility Regime

**File:** `lib/models/regime_ensemble.py`

#### Week 16: RL Portfolio Optimization

**PPO (Proximal Policy Optimization):**
- State: Portfolio weights, stock features, regime, drawdown
- Action: Desired portfolio weights
- Reward: Sharpe ratio - transaction costs
- Library: Stable-Baselines3

**File:** `lib/models/rl_portfolio.py`

#### Week 17: Automation

- ML-based entry filters (`lib/signals/ml_filters.py`)
- Alpha decay detection (`lib/monitoring/alpha_decay.py`)
- Cross-strategy correlation (`lib/signals/correlation.py`)
- Transaction cost optimization (`lib/execution/cost_optimizer.py`)

---

## Phase 4: Paper Trading (Weeks 19-26)

### Setup Paper Trading

1. **Broker Integration** (`lib/execution/broker.py`)
   ```python
   # Zerodha Kite API
   - Authentication
   - Place orders (PAPER MODE)
   - Get positions
   - Track executions
   ```

2. **Execution Engine** (`lib/execution/engine.py`)
   ```python
   # Smart order execution
   - Small orders: Market orders
   - Medium orders: Limit orders at mid-price
   - Large orders: VWAP/TWAP algorithms
   - Slippage tracking
   ```

3. **Monitoring Dashboard** (Streamlit)
   - Real-time P&L
   - Strategy performance
   - IC tracking
   - Risk metrics
   - Alerts

### Paper Trading Checklist

- [ ] Start with 50% capital (₹10L virtual)
- [ ] Run for minimum 2 months
- [ ] Track daily:
  - IC (weekly average > 0.05)
  - Sharpe (rolling 30-day > 1.5)
  - Max DD (< -12%)
  - Slippage (< 0.20%)
- [ ] Iterate and fix issues
- [ ] Validate against backtest results

---

## Phase 5: Live Trading (Week 27+)

### Pre-Flight Checklist

**Before going live:**
- [ ] Paper trading Sharpe > 1.5 for 2 months
- [ ] Max DD < -12%
- [ ] IC > 0.05
- [ ] Data pipeline uptime > 99%
- [ ] No major bugs in 1 month
- [ ] All alerts working
- [ ] Backup and recovery tested
- [ ] Kill switches tested

### Gradual Deployment

**Month 1:**
- Start with 25% capital (₹5L)
- Monitor daily
- Expect deviation from paper trading

**Month 2:**
- If Sharpe > 1.0, increase to 50% (₹10L)
- Continue monitoring

**Month 3:**
- If performance on track, scale to 75-100% (₹15-20L)

### Ongoing Maintenance

**Weekly:**
- IC monitoring for each strategy
- Check for regime transitions
- Review new signals

**Monthly:**
- Performance attribution
- Strategy correlation analysis
- Model retraining (if IC dropped)

**Quarterly:**
- Deep system review
- Research new strategies
- Update backtests

---

## Quick Start Commands

### Start Development Environment
```bash
# Start all services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose logs -f worker

# Stop services
docker-compose down

# Rebuild after code changes
docker-compose up -d --build
```

### Run Data Ingestion
```bash
# Enter worker container
docker-compose exec worker bash

# Run daily data ingestion
python -m lib.data.nse_ingestion --date today

# Backfill historical data
python -m lib.data.nse_ingestion --backfill --start-date 2015-01-01
```

### Train ML Models
```bash
# Train GBDT model
docker-compose exec worker python -m lib.models.gbdt train --horizon 5

# Train regime detection
docker-compose exec worker python -m lib.models.regime_detection train
```

### Run Backtest
```bash
# Backtest a strategy
docker-compose exec worker python -m lib.backtest.engine \
    --strategy momentum \
    --start-date 2020-01-01 \
    --end-date 2024-01-01

# Full system backtest
docker-compose exec worker python -m lib.backtest.engine \
    --all-strategies \
    --start-date 2020-01-01 \
    --end-date 2024-01-01
```

---

## Directory Structure Reference

```
trading-system/
├── api/                          # FastAPI REST API
│   ├── Dockerfile
│   ├── main.py                   # API entry point
│   ├── requirements.txt
│   └── routers/
│       ├── strategies.py         # Strategy endpoints
│       ├── portfolio.py          # Portfolio endpoints
│       └── monitoring.py         # Monitoring endpoints
│
├── worker/                       # Prefect workflows
│   ├── Dockerfile
│   ├── requirements.txt
│   └── flows/
│       ├── data_ingestion.py    # Daily data ingestion flow
│       ├── feature_engineering.py # Feature generation flow
│       ├── model_training.py    # ML model training flow
│       ├── signal_generation.py # Generate trading signals
│       └── trading.py           # Execute trades flow
│
├── dashboard/                    # Streamlit dashboard
│   ├── Dockerfile
│   ├── app.py                   # Main dashboard app
│   ├── requirements.txt
│   └── pages/
│       ├── portfolio.py         # Portfolio view
│       ├── strategies.py        # Strategy performance
│       └── monitoring.py        # System monitoring
│
├── strategies/                   # Trading strategies
│   ├── __init__.py
│   ├── momentum.py              # V1 Cross-sectional momentum
│   ├── stat_arb.py              # V1 Statistical arbitrage
│   ├── earnings_surprise.py     # V1 Earnings surprise
│   ├── analyst_revisions.py     # V1 Analyst revisions
│   ├── multi_factor.py          # V1 Multi-factor
│   ├── gbdt_forecaster.py       # V1 GBDT ML (CORE)
│   ├── gbdt_events.py           # V1 GBDT event-driven
│   ├── volatility_breakout.py   # V1 Volatility breakout
│   ├── vrp_harvesting.py        # V2 Variance risk premium
│   ├── factor_timing.py         # V2 Factor timing
│   ├── cross_asset.py           # V1/V2 Cross-asset signals
│   └── liquidity_provision.py   # V2 Market-making lite
│
├── lib/                          # Shared libraries
│   ├── __init__.py
│   ├── config.py                # Configuration management
│   ├── database.py              # Database utilities
│   │
│   ├── data/                    # Data ingestion & storage
│   │   ├── __init__.py
│   │   ├── nse_ingestion.py    # NSE Bhav Copy
│   │   ├── yahoo_ingestion.py  # Yahoo Finance
│   │   ├── options_ingestion.py # NSE options chain
│   │   ├── fundamentals_scraper.py # Screener.in
│   │   ├── news_ingestion.py   # Google News
│   │   └── storage.py          # Save to DB/Parquet
│   │
│   ├── features/                # Feature engineering
│   │   ├── __init__.py
│   │   ├── price_volume.py     # Technical indicators
│   │   ├── fundamentals.py     # Fundamental features
│   │   ├── cross_asset.py      # Cross-asset features
│   │   ├── sentiment.py        # Sentiment analysis
│   │   └── pipeline.py         # Feature pipeline
│   │
│   ├── models/                  # ML models
│   │   ├── __init__.py
│   │   ├── regime_detection.py # V1 HMM regime
│   │   ├── regime_ensemble.py  # V2 Ensemble regime
│   │   ├── gbdt.py             # GBDT training/prediction
│   │   ├── rl_portfolio.py     # V2 RL portfolio optimization
│   │   ├── rl_hedging.py       # V2 RL hedging
│   │   └── validation.py       # Walk-forward CV
│   │
│   ├── signals/                 # Signal processing
│   │   ├── __init__.py
│   │   ├── filters.py          # V1 Entry filters
│   │   ├── ml_filters.py       # V2 ML-based filters
│   │   ├── correlation.py      # V2 Cross-strategy correlation
│   │   └── abstention.py       # V2 Abstention logic
│   │
│   ├── portfolio/               # Portfolio construction
│   │   ├── __init__.py
│   │   ├── mean_variance.py    # V1 Markowitz optimization
│   │   ├── sizing.py           # Position sizing (Kelly)
│   │   └── rebalancing.py      # Rebalancing logic
│   │
│   ├── risk/                    # Risk management
│   │   ├── __init__.py
│   │   ├── limits.py           # Position limits
│   │   ├── drawdown.py         # Drawdown controls
│   │   ├── hedging.py          # V1 Static hedging
│   │   └── var.py              # VaR calculation
│   │
│   ├── execution/               # Order execution
│   │   ├── __init__.py
│   │   ├── broker.py           # Zerodha Kite integration
│   │   ├── engine.py           # Execution engine
│   │   ├── cost_optimizer.py   # V2 Transaction cost optimization
│   │   └── slippage.py         # Slippage tracking
│   │
│   ├── backtest/                # Backtesting
│   │   ├── __init__.py
│   │   ├── engine.py           # Backtesting engine
│   │   ├── metrics.py          # Performance metrics
│   │   └── visualization.py    # Backtest charts
│   │
│   └── monitoring/              # Monitoring & alerts
│       ├── __init__.py
│       ├── metrics.py          # Metric calculation
│       ├── alerts.py           # Alert system
│       ├── alpha_decay.py      # V2 Alpha decay detection
│       └── performance_attribution.py # Attribution analysis
│
├── tests/                       # Test suite
│   ├── unit/                   # Unit tests
│   ├── integration/            # Integration tests
│   └── backtest_validation/    # Backtest validation
│
├── config/                      # Configuration files
│   ├── database.yaml
│   ├── strategies.yaml
│   └── risk_limits.yaml
│
├── monitoring/                  # Monitoring configurations
│   ├── prometheus.yml
│   └── grafana/
│       ├── dashboards/
│       └── datasources/
│
└── kubernetes/                  # Kubernetes manifests
    ├── config/
    ├── secrets/
    ├── deployments/
    └── services/
```

---

## Next Steps

1. **Review this guide** and the existing code
2. **Set up local development environment** using Docker Compose
3. **Start with Phase 1**: Data ingestion
4. **Progress to Phase 2**: Strategy implementation
5. **Complete V1** before moving to V2
6. **Paper trade extensively** before live trading

## Support

For questions or issues:
1. Check existing code and comments
2. Review master plan and architecture docs
3. Create an issue in the repository
