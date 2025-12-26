# TRADING SYSTEM - TECH STACK & ARCHITECTURE
## Cloud-Native, Local-Compatible, Budget-Conscious

---

## TABLE OF CONTENTS

1. [Architecture Overview](#architecture-overview)
2. [Core Technology Stack](#core-technology-stack)
3. [Infrastructure Options](#infrastructure-options)
4. [Development vs Production Setup](#development-vs-production-setup)
5. [Cost Analysis](#cost-analysis)
6. [Deployment Strategy](#deployment-strategy)
7. [Recommended Stack Decision](#recommended-stack-decision)

---

## ARCHITECTURE OVERVIEW

### High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   Streamlit  │  │   Grafana    │  │  Jupyter     │         │
│  │  Dashboard   │  │  Monitoring  │  │  Notebooks   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     APPLICATION LAYER                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   FastAPI    │  │   Worker     │  │   Scheduler  │         │
│  │   REST API   │  │   Services   │  │   (Prefect)  │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     PROCESSING LAYER                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Data Ingest  │  │   Feature    │  │  Strategy    │         │
│  │   Pipeline   │  │  Engineering │  │   Engine     │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  ML Training │  │   Backtest   │  │    Risk      │         │
│  │   Pipeline   │  │    Engine    │  │  Management  │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                       DATA LAYER                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  PostgreSQL  │  │    Parquet   │  │    Redis     │         │
│  │  (TimescaleDB│  │    Files     │  │   (Cache)    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐                           │
│  │    MLflow    │  │     DVC      │                           │
│  │ Model Registry│  │ Data Versioning│                         │
│  └──────────────┘  └──────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                   EXTERNAL SERVICES                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  NSE/BSE     │  │   Broker     │  │   Cloud      │         │
│  │  Data APIs   │  │   APIs       │  │   Storage    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

### Design Principles

1. **Cloud-Native but Cloud-Agnostic:** Works on any cloud or local machine
2. **Containerized:** Everything runs in Docker containers
3. **Microservices (Light):** Separate concerns but not over-engineered
4. **Scalable:** Can handle ₹20L now, ₹5Cr later
5. **Cost-Effective:** Optimize for budget constraints
6. **Observable:** Comprehensive logging and monitoring

---

## CORE TECHNOLOGY STACK

### 1. Programming Language

**Python 3.11+**

**Rationale:**
- Industry standard for quant finance and ML
- Rich ecosystem (pandas, numpy, scikit-learn, etc.)
- Excellent broker API support in India
- Your expertise

**Alternatives Considered:**
- Julia: Faster but smaller ecosystem, harder to find libraries
- R: Good for statistics but weaker for production systems
- C++: Overkill for swing trading (not HFT), harder to develop

**Decision:** Python 3.11+ (required)

---

### 2. Data Storage

#### 2A. Structured Data (Prices, Fundamentals, Features)

**PostgreSQL 15+ with TimescaleDB Extension**

**Why PostgreSQL:**
- ACID compliance (critical for point-in-time correctness)
- Excellent time-series support with TimescaleDB
- Mature, reliable, well-documented
- Free and open-source
- Works identically on local and cloud

**TimescaleDB Benefits:**
- Automatic partitioning by time
- Continuous aggregates (pre-computed rollups)
- Compression (70-90% space savings)
- Fast time-series queries

**Schema Design:**
```
databases:
  - trading_system
    schemas:
      - raw_data (NSE bhav, fundamentals, news)
      - features (engineered features, point-in-time correct)
      - models (predictions, scores, metadata)
      - positions (current holdings, orders, executions)
      - monitoring (IC, performance metrics, alerts)
```

**Alternatives Considered:**
- ClickHouse: Faster for analytics but overkill for our scale
- MongoDB: NoSQL not ideal for financial data (need ACID)
- InfluxDB: Time-series only, less flexible

**Decision:** PostgreSQL + TimescaleDB (required)

---

#### 2B. Large Historical Datasets (10+ years OHLCV)

**Parquet Files (Apache Parquet)**

**Why Parquet:**
- Columnar format (50-80% smaller than CSV)
- Fast columnar queries (read only needed columns)
- Compression built-in (snappy/gzip)
- Works with Polars, DuckDB, Pandas
- Can store on local disk or cloud storage (S3/GCS)

**Structure:**
```
data/
  raw/
    ohlcv/
      year=2015/
        month=01/
          stocks.parquet
      year=2024/
        month=12/
          stocks.parquet
  processed/
    features/
      year=2024/
        features.parquet
```

**Alternatives Considered:**
- CSV: Human-readable but 5-10x larger, slower to read
- HDF5: Fast but less portable, harder to query
- PostgreSQL only: Works but expensive for huge datasets

**Decision:** Parquet for historical data (required)

---

#### 2C. Caching Layer (Optional but Recommended)

**Redis 7+**

**Why Redis:**
- In-memory cache for frequently accessed data
- Pub/sub for real-time updates
- Fast (sub-millisecond reads)
- Simple to deploy

**Use Cases:**
- Cache latest prices (updated every minute during market hours)
- Cache model predictions (avoid recomputing)
- Real-time signal distribution
- Session storage for web dashboard

**Alternatives:**
- Memcached: Simpler but less features
- None: Can skip initially, add later if needed

**Decision:** Redis (Phase 2-3, not critical initially)

---

### 3. Data Processing

**Primary: Polars 0.19+**

**Why Polars:**
- **10-100x faster** than pandas for large datasets
- Lazy evaluation (query optimization)
- Multi-threaded by default
- Better memory management
- Native Parquet support
- SQL-like syntax (easy to learn)

**Example Performance:**
- Load 1M rows CSV: Pandas 5s, Polars 0.5s
- Group-by aggregation: Pandas 3s, Polars 0.3s

**Fallback: Pandas 2.0+**

**When to Use Pandas:**
- Broker API libraries (often return pandas DataFrames)
- Legacy code, tutorials use pandas
- Some ML libraries expect pandas

**Strategy:** Use Polars for heavy lifting, pandas for compatibility

**Alternatives:**
- Dask: Distributed pandas, but overhead for our scale
- Spark: Overkill for ₹20L capital

**Decision:** Polars (primary), Pandas (fallback)

---

**DuckDB 0.9+ (SQL on Parquet)**

**Why DuckDB:**
- Embedded SQL database (like SQLite but columnar)
- Reads Parquet directly (no loading into memory)
- Fast aggregations on large files
- Works in-process (no server needed)

**Use Case:**
- Ad-hoc queries on historical data
- Quick analysis in Jupyter notebooks
- Joining Parquet files

**Decision:** DuckDB (Phase 2+, very useful for analysis)

---

### 4. Machine Learning

#### 4A. Core ML Framework

**LightGBM 4.0+**

**Why LightGBM:**
- Industry standard for tabular data (Two Sigma, Citadel use it)
- Faster than XGBoost (2-10x)
- Lower memory usage
- Built-in categorical feature support
- Better handling of missing values

**Alternatives:**
- XGBoost: Slightly slower but more mature (keep as backup)
- CatBoost: Good but slower training

**Decision:** LightGBM (primary), XGBoost (backup)

---

#### 4B. Deep Learning (Optional)

**PyTorch 2.0+ (if needed for RL, transformers)**

**Why PyTorch:**
- More Pythonic than TensorFlow
- Better for research/experimentation
- Stable-Baselines3 (RL library) uses PyTorch
- HuggingFace transformers support

**When to Use:**
- Reinforcement Learning (PPO, SAC)
- NLP for sentiment analysis (FinBERT)
- If GBDT plateaus and need TCN/Transformers

**Alternatives:**
- TensorFlow: More production-focused but less flexible
- JAX: Cutting-edge but smaller ecosystem

**Decision:** PyTorch (Phase 3+, only if needed)

---

#### 4C. Reinforcement Learning

**Stable-Baselines3 2.0+**

**Why SB3:**
- Best-maintained RL library for PyTorch
- Pre-implemented PPO, SAC, A2C, etc.
- Good documentation and examples
- Works with Gymnasium (successor to OpenAI Gym)

**Decision:** Stable-Baselines3 (Phase 3 for portfolio optimization)

---

#### 4D. Traditional ML

**Scikit-learn 1.3+**

**Use Cases:**
- Preprocessing (scaling, encoding)
- Simple models (logistic regression baselines)
- Clustering (hierarchical regime detection)
- Metrics and evaluation

**Decision:** Scikit-learn (all phases)

---

### 5. Backtesting

**Option 1: Vectorbt Pro (Paid, ₹8k-15k/year)**

**Pros:**
- Fastest vectorized backtesting
- Portfolio-level optimization
- Built-in metrics (Sharpe, Calmar, etc.)
- Great visualizations

**Cons:**
- Paid (though reasonable)
- Less customizable

---

**Option 2: Backtrader (Free)**

**Pros:**
- Free and open-source
- Mature, well-documented
- Flexible (can customize everything)
- Event-driven (realistic)

**Cons:**
- Slower (not vectorized)
- More complex setup

---

**Option 3: Custom Vectorized Backtesting**

**Pros:**
- Full control
- Can optimize exactly for your use case
- Free

**Cons:**
- Need to build everything
- Takes time (2-3 weeks)

---

**Recommendation:**
- **Phase 1-2:** Build simple custom vectorized backtest (using Polars/NumPy)
- **Phase 3+:** Evaluate Vectorbt Pro (if budget allows) or stick with custom

**Decision:** Custom vectorized (Phase 1-2), consider Vectorbt Pro later

---

### 6. Workflow Orchestration

**Prefect 2.0+ (Recommended)**

**Why Prefect:**
- Modern, Python-native (no XML/YAML configuration)
- Great for ML workflows
- Local development easy (no need to run server for dev)
- Cloud offering available (Prefect Cloud) but can self-host
- Better error handling than Airflow
- Lighter weight

**Sample Workflows:**
- Daily data ingestion (6 PM)
- Weekly feature engineering (Sunday)
- Monthly model retraining (first Sunday)
- Continuous monitoring (every 5 minutes during market hours)

**Alternatives:**

**Airflow 2.7+:**
- More mature, larger ecosystem
- Heavy (needs multiple services: scheduler, web, database)
- Better for very complex DAGs

**Dagster:**
- Data-aware (knows about data dependencies)
- Good for data engineering
- Smaller community

**Cron + Custom Scripts:**
- Simplest, no dependencies
- Hard to manage as complexity grows

**Decision:** Prefect 2.0+ (best balance of power and simplicity)

---

### 7. Monitoring & Observability

#### 7A. Metrics & Alerting

**Prometheus + Grafana**

**Prometheus:**
- Time-series metrics database
- Pull-based (scrapes metrics from services)
- Powerful query language (PromQL)
- Integrates with everything

**Grafana:**
- Beautiful dashboards
- Alerting (email, Slack, SMS)
- Supports multiple data sources (Prometheus, PostgreSQL, etc.)

**Metrics to Track:**
- IC (Information Coefficient) per strategy
- Portfolio returns, Sharpe, drawdown
- System health (CPU, memory, disk)
- Data pipeline success rate
- API request latency
- Execution slippage

**Alternatives:**
- Datadog: Excellent but expensive (₹50k+/year)
- New Relic: Similar to Datadog
- CloudWatch (AWS): Vendor lock-in

**Decision:** Prometheus + Grafana (free, powerful)

---

#### 7B. ML Experiment Tracking

**MLflow 2.8+**

**Why MLflow:**
- Track experiments (hyperparameters, metrics, artifacts)
- Model registry (version control for ML models)
- Model serving (deploy models as REST API)
- Free and open-source

**Use Cases:**
- Track GBDT hyperparameter tuning
- Compare different feature sets
- Version control trained models
- A/B test models in production

**Alternatives:**
- Weights & Biases: Great but has usage limits on free tier
- Neptune.ai: Similar to W&B
- Custom tracking: Possible but reinventing wheel

**Decision:** MLflow (required for ML workflows)

---

#### 7C. Logging

**Structured Logging: structlog**

**Why structlog:**
- Structured JSON logs (easy to parse and search)
- Context binding (add request ID, user ID to all logs)
- Performance (faster than standard logging)

**Log Aggregation:**
- **Local:** Write to files, rotate daily
- **Cloud:** Send to Loki (works with Grafana) or CloudWatch Logs

**Decision:** structlog for application logging

---

### 8. Web Framework & APIs

**FastAPI 0.104+**

**Why FastAPI:**
- Modern, async (handles concurrent requests well)
- Auto-generates API documentation (Swagger/OpenAPI)
- Type hints (catches bugs early)
- Fastest Python web framework
- WebSocket support (for real-time updates)

**Use Cases:**
- REST API for dashboard
- Webhook receivers (broker order updates)
- Model serving (get predictions via API)
- Admin panel (trigger backtests, retrain models)

**Alternatives:**
- Flask: Simpler but synchronous (slower)
- Django: Heavy (for full web apps), overkill

**Decision:** FastAPI (required)

---

**Streamlit 1.28+ (For Dashboards)**

**Why Streamlit:**
- Build interactive dashboards with pure Python (no HTML/CSS/JS)
- Fast prototyping (minutes to create a dashboard)
- Built-in widgets (sliders, charts, tables)
- Easy to deploy

**Use Cases:**
- Portfolio performance dashboard
- Strategy backtesting interface
- IC monitoring charts
- Data quality checks

**Alternatives:**
- Plotly Dash: More customizable but more complex
- Gradio: Good for ML model demos, less for dashboards

**Decision:** Streamlit for quick dashboards, Grafana for monitoring

---

### 9. Broker Integration

**Zerodha Kite Connect API (Primary)**

**Why Zerodha:**
- Most popular broker in India for algo trading
- Well-documented API
- Python SDK available
- Websocket support for live data
- Reasonable pricing (₹2k/month)

**Features:**
- Place/modify/cancel orders
- Get positions, holdings
- Historical data (but limited, need separate data subscription)
- Live market data (WebSocket)

**Backup: Upstox API**

**Why Keep Backup:**
- API downtime risk
- Pricing changes
- Feature differences

**Decision:** Zerodha Kite (primary), Upstox (backup)

---

### 10. Containerization

**Docker + Docker Compose**

**Why Docker:**
- Works identically on local and cloud
- Dependency isolation (no conflicts)
- Easy to replicate environment
- Industry standard

**Docker Compose:**
- Define multi-container apps (PostgreSQL + Redis + API + Worker)
- One command to start everything: `docker-compose up`
- Great for local development

**Container Strategy:**
```
services:
  - postgres (TimescaleDB)
  - redis
  - api (FastAPI)
  - worker (Prefect agent)
  - streamlit (dashboard)
  - grafana
  - prometheus
  - mlflow
```

**Alternatives:**
- Podman: Docker alternative, but less ecosystem support
- No containers: Harder to replicate, dependency hell

**Decision:** Docker + Docker Compose (required)

---

### 11. Version Control

#### 11A. Code

**Git + GitHub/GitLab**

**Why:**
- Industry standard
- Free private repositories
- CI/CD integration
- Code review

**Decision:** Git (required)

---

#### 11B. Data

**DVC (Data Version Control) 3.0+**

**Why DVC:**
- Git-like interface for data files
- Tracks large files (Parquet, models)
- Works with cloud storage (S3, GCS)
- Reproducible pipelines

**Use Cases:**
- Version historical data
- Track model artifacts
- Reproduce experiments

**Alternatives:**
- Git LFS: Simpler but less features
- Manual versioning: Error-prone

**Decision:** DVC (Phase 2+)

---

### 12. Testing

**Pytest 7.4+**

**Why Pytest:**
- Most popular Python testing framework
- Fixtures (setup/teardown)
- Parametrized tests
- Great plugins (coverage, benchmarks)

**Test Types:**
- Unit tests (individual functions)
- Integration tests (data pipeline, API)
- Backtest validation tests (known edge cases)

**Decision:** Pytest (required)

---

### 13. Development Tools

**IDE: VS Code or PyCharm**

**VS Code:**
- Free, lightweight
- Great Python extensions
- Built-in Git, Docker support
- Remote development (SSH to cloud)

**PyCharm Professional:**
- Best Python IDE
- Database tools built-in
- Better refactoring
- Paid (₹8k/year, free for students)

**Decision:** Your choice (both excellent)

---

**Jupyter Lab 4.0+**

**Why:**
- Interactive development
- Data exploration
- Prototyping strategies
- Visualization

**Decision:** Jupyter Lab for exploration

---

**Pre-commit Hooks**

**Why:**
- Enforce code quality (black, isort, flake8)
- Run tests before commit
- Prevent bad code from entering repo

**Decision:** pre-commit (recommended)

---

## INFRASTRUCTURE OPTIONS

### Option 1: Local Machine Only (₹0/month)

**Pros:**
- Zero cloud costs
- Full control
- No network latency
- Good for development and paper trading

**Cons:**
- No redundancy (if machine crashes, system down)
- Limited by local hardware (16GB RAM, 4-8 cores)
- Must keep machine running 24/7 for live trading
- No auto-scaling

**Minimum Hardware:**
- CPU: 4 cores (8 recommended)
- RAM: 16GB (32GB better for ML training)
- Storage: 500GB SSD (1TB recommended)
- Internet: Stable connection (backup 4G/5G)

**Use Cases:**
- Development
- Backtesting
- Paper trading
- Live trading (if you have UPS and stable internet)

**Recommendation:** Use for Phase 1-4, then decide on cloud

---

### Option 2: Hybrid (Local Dev + Small Cloud for Production)

**Local: Development, Backtesting, Analysis**
- Run everything locally during development
- Fast iteration
- No cloud costs during development

**Cloud: Production (Live Trading, Monitoring)**

**Option 2A: DigitalOcean Droplet**
- **Cost:** ₹1,500-3,000/month (₹18k-36k/year)
- **Specs:** 4 vCPU, 8GB RAM, 160GB SSD
- **Pros:** Simple, cheap, good for small-scale
- **Cons:** No managed services, you manage everything

**Option 2B: AWS Lightsail**
- **Cost:** Similar to DigitalOcean (~₹2,000/month)
- **Pros:** Access to AWS services if needed
- **Cons:** More complex than DO

**Option 2C: Render.com / Railway.app**
- **Cost:** ₹2,000-4,000/month
- **Pros:** Managed deployment, auto-scaling, easier than raw VPS
- **Cons:** Less control

**Recommendation:** Hybrid (Local + DigitalOcean for live trading)

---

### Option 3: Full Cloud (All on Cloud)

**AWS / GCP / Azure**

**Components:**
- **Compute:** EC2 / Compute Engine / VM (₹3k-8k/month)
- **Database:** RDS PostgreSQL / Cloud SQL (₹5k-10k/month) OR self-managed (₹0)
- **Storage:** S3 / GCS / Azure Blob (₹500-2k/month)
- **Monitoring:** CloudWatch / Cloud Logging (₹1k-3k/month)

**Total Cost:** ₹10k-25k/month (₹1.2L-3L/year)

**Pros:**
- Managed services (less maintenance)
- Auto-scaling
- High availability (99.9%+ uptime)
- Better disaster recovery

**Cons:**
- Expensive for ₹20L capital (5-15% of annual capital!)
- Vendor lock-in
- Overkill for current scale

**Recommendation:** NOT recommended until ₹1Cr+ AUM

---

### Option 4: Serverless (Cloud Functions + Managed Services)

**Architecture:**
- Cloud Functions / Lambda for data ingestion
- Cloud Run for API
- Managed PostgreSQL
- Cloud Storage for Parquet

**Cost:** ₹3k-10k/month (₹36k-1.2L/year)

**Pros:**
- Pay-per-use (cheaper if low usage)
- Auto-scaling
- No server management

**Cons:**
- Cold starts (latency)
- Complexity in debugging
- Not ideal for stateful workflows

**Recommendation:** Possible but not ideal for trading system

---

## DEVELOPMENT VS PRODUCTION SETUP

### Development Setup (Local Machine)

**Docker Compose Configuration:**

```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  postgres:
    image: timescale/timescaledb:latest-pg15
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      POSTGRES_DB: trading_dev
      POSTGRES_USER: trader
      POSTGRES_PASSWORD: dev_password
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  api:
    build: ./api
    volumes:
      - ./api:/app
    environment:
      DATABASE_URL: postgresql://trader:dev_password@postgres/trading_dev
      REDIS_URL: redis://redis:6379
    ports:
      - "8000:8000"
    depends_on:
      - postgres
      - redis

  streamlit:
    build: ./dashboard
    volumes:
      - ./dashboard:/app
    ports:
      - "8501:8501"
    depends_on:
      - api

  jupyter:
    image: jupyter/scipy-notebook
    volumes:
      - ./notebooks:/home/jovyan/work
    ports:
      - "8888:8888"

  mlflow:
    image: ghcr.io/mlflow/mlflow:latest
    ports:
      - "5000:5000"
    volumes:
      - mlflow_data:/mlflow
    command: mlflow server --host 0.0.0.0 --backend-store-uri sqlite:///mlflow/mlflow.db --default-artifact-root /mlflow/artifacts

volumes:
  postgres_data:
  mlflow_data:
```

**Commands:**
```bash
# Start all services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose logs -f api

# Stop all services
docker-compose down
```

---

### Production Setup (Cloud)

**Docker Compose Configuration:**

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  postgres:
    image: timescale/timescaledb:latest-pg15
    restart: always
    volumes:
      - /data/postgres:/var/lib/postgresql/data
    environment:
      POSTGRES_DB: ${DB_NAME}
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    # No port exposure (only accessible within Docker network)

  redis:
    image: redis:7-alpine
    restart: always
    command: redis-server --appendonly yes
    volumes:
      - /data/redis:/data

  api:
    image: ghcr.io/your-username/trading-api:latest
    restart: always
    environment:
      DATABASE_URL: ${DATABASE_URL}
      REDIS_URL: redis://redis:6379
      BROKER_API_KEY: ${BROKER_API_KEY}
    depends_on:
      - postgres
      - redis
    ports:
      - "8000:8000"

  worker:
    image: ghcr.io/your-username/trading-worker:latest
    restart: always
    environment:
      DATABASE_URL: ${DATABASE_URL}
      REDIS_URL: redis://redis:6379
    depends_on:
      - postgres
      - redis

  streamlit:
    image: ghcr.io/your-username/trading-dashboard:latest
    restart: always
    ports:
      - "8501:8501"
    depends_on:
      - api

  prometheus:
    image: prom/prometheus:latest
    restart: always
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana:latest
    restart: always
    volumes:
      - grafana_data:/var/lib/grafana
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
    ports:
      - "3000:3000"
    depends_on:
      - prometheus

volumes:
  prometheus_data:
  grafana_data:
```

**Deployment:**
```bash
# SSH into cloud server
ssh trader@your-server.com

# Pull latest code
git pull

# Build and deploy
docker-compose -f docker-compose.prod.yml up -d --build

# Monitor logs
docker-compose logs -f
```

---

## COST ANALYSIS

### Scenario 1: Fully Local (Phase 1-4)

| Component | Cost |
|-----------|------|
| **Hardware** (if buying new) | ₹80k-1.5L (one-time) |
| Internet (backup 4G) | ₹500/month |
| Electricity (24/7) | ₹1k-2k/month |
| **Total Monthly** | ₹1.5k-2.5k |
| **Total Annual** | ₹18k-30k |

**+ One-time Hardware:** ₹80k-1.5L (if you don't already have a suitable machine)

---

### Scenario 2: Hybrid (Local Dev + Cloud Production)

| Component | Cost |
|-----------|------|
| **Local (Development)** | Same as Scenario 1 (₹1.5k/month) |
| **DigitalOcean Droplet** (4 vCPU, 8GB) | ₹2,400/month |
| **Block Storage** (500GB) | ₹500/month |
| **Backups** | ₹300/month |
| **Data Transfer** | Included (1TB free) |
| **Total Monthly** | ₹4.7k/month |
| **Total Annual** | ₹56k/year |

**Recommendation for ₹20L Capital:** Hybrid is reasonable (2.8% of capital annually)

---

### Scenario 3: Full Cloud (AWS/GCP)

| Component | Cost |
|-----------|------|
| **Compute** (EC2 t3.large) | ₹4,500/month |
| **RDS PostgreSQL** (db.t3.medium) | ₹6,000/month |
| **S3 Storage** (1TB) | ₹2,000/month |
| **Data Transfer** | ₹2,000/month |
| **CloudWatch Logs** | ₹1,000/month |
| **Total Monthly** | ₹15.5k/month |
| **Total Annual** | ₹1.86L/year |

**Recommendation:** Too expensive for ₹20L capital (9.3% annually)

---

### Software/Data Costs

| Item | Cost | Required? |
|------|------|-----------|
| Zerodha Kite API | ₹2k/month (₹24k/year) | Yes (live trading) |
| Trendlyne Lite (analyst estimates) | ₹3.5k/year | Optional (can scrape) |
| Vectorbt Pro | ₹12k/year | Optional (custom backtest works) |
| **Total Software** | ₹27.5k-40k/year | Depends |

---

### Total Cost Summary

| Setup | Monthly | Annual | % of ₹20L Capital |
|-------|---------|--------|-------------------|
| **Local Only** | ₹1.5k-2.5k | ₹18k-30k | 0.9-1.5% |
| **Hybrid** | ₹4.7k | ₹56k | 2.8% |
| **Full Cloud** | ₹15.5k | ₹1.86L | 9.3% |

**+ Software:** ₹27.5k-40k/year (regardless of setup)

**Recommended:** Hybrid (₹56k infra + ₹27.5k software = ₹83.5k/year = 4.2% of capital)

---

## DEPLOYMENT STRATEGY

### Phase 1-2: Local Development Only

**Setup:**
- Everything on local machine
- Docker Compose for services
- Manual data ingestion scripts
- Jupyter for exploration

**Infrastructure:**
- Local PostgreSQL + Redis
- Local file storage (Parquet on SSD)
- No monitoring (just logs)

**Cost:** ₹0 (using existing hardware)

---

### Phase 3: Local Dev + Basic Cloud

**Setup:**
- **Local:** Development, backtesting, analysis
- **Cloud (DigitalOcean):** Production API, scheduler, monitoring

**Migration:**
- Deploy Docker Compose to cloud server
- Set up GitHub Actions for CI/CD
- Automated backups to cloud storage

**Cost:** ₹2.4k/month (cloud server) + ₹2k/month (Kite API if paper trading) = ₹4.4k

---

### Phase 4: Paper Trading

**Setup:**
- Same as Phase 3
- Add Streamlit dashboard on cloud
- Set up Grafana monitoring
- Enable Kite API (paper trading mode)

**Cost:** ₹4.4k/month

---

### Phase 5: Live Trading

**Setup:**
- Same as Phase 4
- Enable live Kite API
- Add redundancy:
  - Database backups (daily)
  - Application health checks
  - Alert system (email/SMS)
  - Fallback mechanisms

**Enhanced Monitoring:**
- Real-time P&L tracking
- Execution monitoring
- IC decay alerts

**Cost:** ₹4.4k/month (infra + API)

---

## RECOMMENDED STACK DECISION

### Core Stack (Required for All Phases)

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Language** | Python 3.11+ | ML ecosystem, broker APIs |
| **Database** | PostgreSQL 15 + TimescaleDB | Time-series, ACID compliance |
| **Data Processing** | Polars (primary), Pandas (fallback) | Performance, compatibility |
| **ML Core** | LightGBM, XGBoost | Tabular data best-in-class |
| **Backtesting** | Custom vectorized (Polars/NumPy) | Free, full control |
| **Orchestration** | Prefect 2.0+ | Modern, ML-friendly |
| **API** | FastAPI | Async, fast, auto-docs |
| **Dashboard** | Streamlit | Quick prototyping |
| **Monitoring** | Prometheus + Grafana | Free, powerful |
| **ML Tracking** | MLflow | Experiment tracking |
| **Containers** | Docker + Docker Compose | Portability |
| **Broker API** | Zerodha Kite | Most popular in India |

---

### Phase-Dependent

| Component | Technology | Phase | Cost |
|-----------|------------|-------|------|
| **Deep Learning** | PyTorch | Phase 3 (RL) | Free |
| **RL Library** | Stable-Baselines3 | Phase 3 | Free |
| **Cache** | Redis | Phase 2 | Free |
| **SQL Engine** | DuckDB | Phase 2 | Free |
| **Data Versioning** | DVC | Phase 2 | Free |
| **Paid Backtest** | Vectorbt Pro | Phase 3+ | ₹12k/year |
| **Analyst Data** | Trendlyne Lite | Phase 2 | ₹3.5k/year |



---

## PROJECT STRUCTURE

```
trading-system/
├── docker-compose.dev.yml
├── docker-compose.prod.yml
├── .env.example
├── .gitignore
├── README.md
│
├── api/                          # FastAPI application
│   ├── Dockerfile
│   ├── main.py
│   ├── routers/
│   ├── models/
│   └── requirements.txt
│
├── worker/                       # Prefect workflows
│   ├── Dockerfile
│   ├── flows/
│   │   ├── data_ingestion.py
│   │   ├── feature_engineering.py
│   │   ├── model_training.py
│   │   └── trading.py
│   └── requirements.txt
│
├── dashboard/                    # Streamlit dashboard
│   ├── Dockerfile
│   ├── app.py
│   └── requirements.txt
│
├── strategies/                   # Trading strategies
│   ├── momentum.py
│   ├── stat_arb.py
│   ├── earnings_surprise.py
│   └── ...
│
├── lib/                          # Shared libraries
│   ├── data/
│   │   ├── ingestion.py
│   │   ├── storage.py
│   │   └── validation.py
│   ├── features/
│   │   ├── price_volume.py
│   │   ├── fundamentals.py
│   │   └── sentiment.py
│   ├── models/
│   │   ├── regime_detection.py
│   │   ├── gbdt.py
│   │   └── rl.py
│   ├── backtest/
│   │   └── engine.py
│   ├── execution/
│   │   ├── broker.py
│   │   └── optimizer.py
│   └── monitoring/
│       ├── metrics.py
│       └── alerts.py
│
├── notebooks/                    # Jupyter notebooks
│   ├── exploration/
│   ├── backtests/
│   └── analysis/
│
├── data/                         # Data storage (gitignored)
│   ├── raw/
│   │   └── ohlcv/
│   ├── processed/
│   │   └── features/
│   └── models/
│
├── config/                       # Configuration
│   ├── database.yaml
│   ├── strategies.yaml
│   └── risk_limits.yaml
│
├── tests/                        # Tests
│   ├── unit/
│   ├── integration/
│   └── backtest_validation/
│
├── monitoring/                   # Monitoring configs
│   ├── prometheus.yml
│   ├── grafana/
│   │   └── dashboards/
│   └── alerts.yml
│
└── scripts/                      # Utility scripts
    ├── setup_database.py
    ├── backfill_data.py
    └── deploy.sh
```

---

## NEXT STEPS

1. **Review this tech stack document** - Any questions or concerns?

2. **Validate local machine specs** - Do you have adequate hardware?

3. **Make infrastructure decision:**
   - Start local only (Phase 1-2)?
   - Plan for hybrid (Phase 3+)?

4. **Set up development environment:**
   - Install Docker
   - Clone repository structure
   - Set up PostgreSQL + Redis locally
   - Configure IDE (VS Code/PyCharm)

5. **Start Phase 1 development** (Week 1)

---
