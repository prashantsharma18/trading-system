# Institutional-Grade Trading System

A comprehensive quantitative trading system implementing 12 diversified alpha strategies with multi-asset allocation, regime detection, and reinforcement learning portfolio optimization.

## Features

- **Multi-Layer Architecture**: 5-layer defense system (Regime → Alpha → Signals → Portfolio → Risk)
- **12 Alpha Strategies**: Momentum, StatArb, Earnings Surprise, GBDT ML, VRP Harvesting, Factor Timing, and more
- **V1 + V2 Implementation**: Baseline + enhanced versions with ML/RL optimization
- **Multi-Asset Allocation**: Dynamic allocation across Equity/Bonds/Gold based on regime
- **Cloud-Native**: Docker Compose for local, Kubernetes-ready for cloud
- **Zero-Cost Data**: Uses free data sources (NSE, Yahoo Finance, web scraping)

## Target Performance

- **Returns**: 30-35% net XIRR
- **Risk**: <12% maximum drawdown
- **Sharpe Ratio**: 2.0-2.5 (V1), 2.5-3.0 (V2)
- **Holding Period**: 5-90 days (swing/positional trading)

## Tech Stack

### Core
- **Language**: Python 3.11+
- **Database**: PostgreSQL 15 + TimescaleDB
- **Data Processing**: Polars (primary), Pandas (fallback)
- **ML**: LightGBM, XGBoost, PyTorch (RL)
- **Orchestration**: Prefect 2.0+
- **API**: FastAPI
- **Monitoring**: Prometheus + Grafana
- **Containerization**: Docker + Docker Compose

### Phase-Dependent
- **RL Library**: Stable-Baselines3 (Phase 3)
- **Cache**: Redis (Phase 2+)
- **ML Tracking**: MLflow
- **Data Versioning**: DVC

## Project Structure

```
trading-system/
├── docker-compose.dev.yml      # Local development
├── docker-compose.prod.yml     # Production deployment
├── kubernetes/                 # K8s manifests
├── api/                        # FastAPI REST API
├── worker/                     # Prefect workflows
├── dashboard/                  # Streamlit dashboard
├── strategies/                 # Trading strategies
├── lib/                        # Shared libraries
│   ├── data/                   # Data ingestion & storage
│   ├── features/               # Feature engineering
│   ├── models/                 # ML models (GBDT, RL)
│   ├── backtest/               # Backtesting engine
│   ├── execution/              # Broker integration
│   └── monitoring/             # Metrics & alerts
├── notebooks/                  # Jupyter analysis
├── data/                       # Data storage (gitignored)
├── config/                     # Configuration
├── tests/                      # Test suite
└── scripts/                    # Utility scripts
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- 16GB+ RAM (32GB recommended for ML training)
- 500GB+ SSD storage

### Local Development

```bash
# Clone repository
git clone <repo-url>
cd trading-system

# Copy environment template
cp .env.example .env
# Edit .env with your configuration

# Start all services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose logs -f

# Access services
# - API: http://localhost:8000
# - Dashboard: http://localhost:8501
# - Grafana: http://localhost:3000
# - MLflow: http://localhost:5000
# - Jupyter: http://localhost:8888
```

### Production Deployment (Cloud)

```bash
# SSH into cloud server
ssh trader@your-server.com

# Pull latest code
git pull

# Build and deploy
docker-compose -f docker-compose.prod.yml up -d --build

# Monitor
docker-compose logs -f
```

### Kubernetes Deployment

```bash
# Apply ConfigMaps and Secrets
kubectl apply -f kubernetes/config/
kubectl apply -f kubernetes/secrets/

# Deploy services
kubectl apply -f kubernetes/deployments/
kubectl apply -f kubernetes/services/

# Verify
kubectl get pods
kubectl get services
```

## Documentation

Comprehensive documentation is organized for easy reference:

### Getting Started
- **[INSTALLATION.md](INSTALLATION.md)** - Complete end-to-end installation guide (45-60 minutes)
- **[GETTING_STARTED.md](GETTING_STARTED.md)** - Quick 5-minute setup for new users
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** - Solutions to common issues

### Project Information
- **[PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)** - What we achieved, current status, performance metrics
- **[IMPLEMENTATION.md](IMPLEMENTATION.md)** - Technical details of what's implemented
- **[IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md)** - Original 26-week roadmap

### Original Design Documents
- **[trading-system-master-plan.md](trading-system-master-plan.md)** - Original master plan (reference)
- **[tech-stack-architecture.md](tech-stack-architecture.md)** - Technology stack decisions (reference)

### Scripts & Operations
- **[scripts/README.md](scripts/README.md)** - Complete scripts documentation
- **[scripts/MIGRATION_GUIDE.md](scripts/MIGRATION_GUIDE.md)** - Scripts reorganization reference

### Historical Documents
- **[docs/archive/](docs/archive/)** - Phase-specific status, fixes, and development notes

## Current Project Status

**Phase Completion**: 40% (2 of 5 phases complete)

**Completed Phases**:
- ✅ **Phase 1**: Data Ingestion (NSE, Yahoo Finance, Screener.in, Economic Times)
- ✅ **Phase 2**: Feature Engineering (97 features) + ML Models (HMM + GBDT)

**Key Achievement**: **GBDT Sharpe Ratio 2.45** (63% above target)

**Pending Phases**:
- ⏳ **Phase 3**: Portfolio Optimization
- ⏳ **Phase 4**: Risk Management
- ⏳ **Phase 5**: Production Deployment

See [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md) for detailed metrics and achievements.

## Implementation Phases

### Phase 1: Foundation (Weeks 1-4)
- ✅ Project structure
- ✅ Docker setup
- 🔄 Data pipeline (NSE Bhav Copy)
- 🔄 PostgreSQL + TimescaleDB
- 🔄 Basic regime detection (HMM)

### Phase 2: Core Strategies (Weeks 5-12)
- 8 V1 strategies
- Entry filters
- Portfolio optimization
- Risk management
- Backtesting

### Phase 3: Advanced Features (Weeks 13-18)
- V2 strategy enhancements
- Ensemble regime detection
- RL portfolio optimization
- ML-based filters
- Abstention logic

### Phase 4: Paper Trading (Weeks 19-26)
- Live paper trading
- Monitoring dashboard
- Performance tracking
- Refinements

### Phase 5: Live Trading (Week 27+)
- Gradual capital deployment
- Continuous monitoring
- Strategy adaptation

## Data Sources (Free)

- **OHLCV**: NSE Bhav Copy (daily)
- **Fundamentals**: Screener.in (web scraping)
- **Earnings**: NSE/BSE announcements
- **News**: Google News API
- **Sentiment**: FinBERT (Hugging Face)
- **Options**: NSE options chain
- **Cross-Asset**: Yahoo Finance (USD/INR, Crude, Gold)
- **Macro**: RBI, FRED APIs

**Optional Paid**: Trendlyne Lite (₹3.5k/year) for analyst estimates

## Risk Management

- **Position Limits**: Max 10% per stock, 30% per sector
- **Drawdown Controls**: Automated hedging at -8%, -10%, -12%
- **VaR Monitoring**: 95% VaR <2.5% of portfolio
- **Abstention Logic**: 7 triggers to avoid trading
- **Dynamic Hedging**: RL-based hedge ratio optimization (V2)

## Monitoring

### Key Metrics
- IC (Information Coefficient)
- Sharpe Ratio (rolling 60-day)
- Maximum Drawdown
- Win Rate
- Strategy Correlations
- Execution Slippage

### Alerts
- IC decay detection
- Drawdown thresholds
- Data quality issues
- System health checks
- Regime transitions

## Testing

```bash
# Run all tests
pytest tests/

# Run specific test suite
pytest tests/unit/
pytest tests/integration/
pytest tests/backtest_validation/

# With coverage
pytest --cov=lib --cov-report=html
```

## Development

```bash
# Install pre-commit hooks
pre-commit install

# Format code
black .
isort .

# Lint
flake8 lib/ api/ worker/

# Type checking
mypy lib/ api/
```

## Cost Analysis

### Local Only
- **Hardware**: ₹80k-1.5L (one-time)
- **Monthly**: ₹1.5k-2.5k (internet + electricity)
- **Annual**: ₹18k-30k

### Hybrid (Local Dev + Cloud Prod)
- **Monthly**: ₹4.7k (includes DigitalOcean droplet)
- **Annual**: ₹56k infrastructure + ₹27.5k software = ₹83.5k
- **% of Capital**: 4.2% of ₹20L

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## License

Private - All Rights Reserved

## Contact

For questions or support, please create an issue in the repository.

## Disclaimer

This software is for educational purposes only. Use at your own risk. Past performance does not guarantee future results. Trading involves substantial risk of loss.
