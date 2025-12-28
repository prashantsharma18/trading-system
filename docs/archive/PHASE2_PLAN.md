# Phase 2: Feature Engineering & V1 Strategies

**Timeline:** Weeks 5-12 (Current phase)
**Goal:** Build feature pipeline and implement 5 V1 trading strategies
**Status:** 🚧 In Progress

---

## Overview

Phase 2 focuses on building the **core alpha generation engine**:
1. ✅ Data available (2 years, 50 stocks, 6 assets)
2. 🚧 Feature engineering pipeline
3. 🚧 V1 trading strategies (5 strategies)
4. 🚧 Backtesting framework
5. 🚧 GBDT forecaster (ML engine)

---

## Phase 2 Components

### Week 5-6: Feature Engineering Foundation

**Goal:** Build point-in-time correct feature pipeline

#### 1. Technical Indicators (`lib/features/price_volume.py`)

**Price-based features:**
- Returns: 1d, 5d, 20d, 60d, 252d (momentum)
- Volatility: 20d, 60d rolling std
- Price ratios: close/SMA(20), close/SMA(50), close/SMA(200)
- Price channels: 52-week high/low distance
- Bollinger Bands: position, width
- ATR (Average True Range): 14-day, 30-day

**Volume-based features:**
- Volume ratios: vol/SMA(20), vol/SMA(60)
- Dollar volume: price × volume
- Volume surge: current vs average
- On-Balance Volume (OBV)
- Accumulation/Distribution line

**Momentum indicators:**
- RSI (14-day, 30-day)
- MACD (12-26-9)
- Stochastic oscillator
- ROC (Rate of Change)
- ADX (trend strength)

**Implementation:**
```python
class TechnicalFeatures:
    def calculate_returns(df: pl.DataFrame, periods: list[int]) -> pl.DataFrame
    def calculate_volatility(df: pl.DataFrame, windows: list[int]) -> pl.DataFrame
    def calculate_momentum_indicators(df: pl.DataFrame) -> pl.DataFrame
    def calculate_volume_features(df: pl.DataFrame) -> pl.DataFrame
```

#### 2. Cross-Asset Features (`lib/features/cross_asset.py`)

**Cross-asset signals:**
- USD/INR momentum (currency strength)
- Gold returns (risk-off indicator)
- Crude oil returns (energy sector signal)
- SPX returns (global market sentiment)
- NIFTY50 returns (local market sentiment)
- VIX level (volatility regime)

**Implementation:**
```python
class CrossAssetFeatures:
    def get_asset_returns(asset: str, periods: list[int]) -> pl.DataFrame
    def calculate_correlations(stocks_df: pl.DataFrame, assets_df: pl.DataFrame) -> pl.DataFrame
```

#### 3. Regime Detection (`lib/features/regime.py`)

**HMM-based regime classification:**
- States: Bull, Bear, High Vol, Low Vol
- Features: Returns, volatility, VIX
- Library: hmmlearn
- Output: Regime probability for each day

**Implementation:**
```python
class RegimeDetector:
    def fit_hmm(returns: np.ndarray, n_states: int = 4) -> GaussianHMM
    def predict_regime(model: GaussianHMM, current_data: np.ndarray) -> int
    def get_regime_probabilities(model: GaussianHMM) -> np.ndarray
```

#### 4. Feature Pipeline (`lib/features/pipeline.py`)

**Orchestration:**
- Load raw OHLCV data
- Calculate all features
- Ensure point-in-time correctness
- Handle missing data
- Save to `features.ohlcv_features` table

**Implementation:**
```python
class FeaturePipeline:
    def generate_features(start_date: datetime, end_date: datetime) -> pl.DataFrame
    def update_features_incremental(last_date: datetime) -> pl.DataFrame
    def validate_no_lookahead_bias() -> bool
```

---

### Week 7-8: V1 Strategies Implementation

#### Strategy 1: Cross-Sectional Momentum (`strategies/momentum.py`)

**Logic:**
1. Calculate 6-month returns for all stocks
2. Rank stocks by returns
3. Long top 20% (10 stocks)
4. Rebalance monthly

**Implementation:**
```python
class MomentumStrategy(BaseStrategy):
    def generate_signals(self, date: datetime) -> pl.DataFrame:
        # Rank stocks by 6-month returns
        # Return top 20% as buy signals

    def rebalance_frequency(self) -> str:
        return "monthly"
```

**Expected Performance:**
- Sharpe: 1.2-1.5
- Annual Return: 15-20%
- Max DD: -15%

#### Strategy 2: Earnings Surprise (`strategies/earnings_surprise.py`)

**Logic:**
1. Monitor earnings announcements (manual for now)
2. If EPS/Revenue beats > 5%
3. Enter within 3 days
4. Hold for 20-30 days

**Implementation:**
```python
class EarningsSurpriseStrategy(BaseStrategy):
    def check_earnings_beat(self, symbol: str, date: datetime) -> bool:
        # Check if earnings beat consensus

    def generate_signals(self, date: datetime) -> pl.DataFrame:
        # Scan for recent earnings beats
        # Return buy signals
```

**Note:** Will need manual earnings data input initially. Can automate later.

#### Strategy 3: Statistical Arbitrage (`strategies/stat_arb.py`)

**Logic:**
1. Run PCA on stock returns → 5 principal components
2. Calculate residuals (stock return - factor loading)
3. Trade when residual > 2σ (mean reversion)
4. Half-life: 10-20 days

**Implementation:**
```python
class StatArbStrategy(BaseStrategy):
    def fit_pca(self, returns_matrix: np.ndarray, n_components: int = 5):
        # Fit PCA model

    def calculate_residuals(self, returns: np.ndarray, pca_model) -> np.ndarray:
        # Get residuals from PCA

    def generate_signals(self, date: datetime) -> pl.DataFrame:
        # Trade on residual extremes
```

**Expected Performance:**
- Sharpe: 1.5-2.0 (mean reversion is reliable)
- Win rate: 55-60%
- Holding period: 10-20 days

#### Strategy 4: Multi-Factor (`strategies/multi_factor.py`)

**Logic:**
1. Score stocks on 3 factors:
   - Momentum (6-month returns)
   - Value (P/E ratio - when we have fundamentals)
   - Quality (ROE - when we have fundamentals)
2. Combine scores with equal weights
3. Long top 20%
4. Rebalance monthly

**Implementation:**
```python
class MultiFactorStrategy(BaseStrategy):
    def score_momentum(self, df: pl.DataFrame) -> pl.DataFrame:
        # Momentum score 0-100

    def score_value(self, df: pl.DataFrame) -> pl.DataFrame:
        # Value score (lower P/E = higher score)

    def combine_scores(self, scores: dict) -> pl.DataFrame:
        # Equal weight combination
```

**Note:** Start with momentum-only, add value/quality when fundamentals available.

#### Strategy 5: GBDT Forecaster (`strategies/gbdt_forecaster.py`) ⭐ **MOST IMPORTANT**

**This is your core ML engine!**

**Logic:**
1. Features: 100+ technical + cross-asset + regime features
2. Targets: 5-day, 30-day forward returns
3. Model: LightGBM with walk-forward validation
4. IC monitoring: Track prediction accuracy weekly
5. Auto-retrain: When IC drops below 0.03

**Implementation:**
```python
class GBDTForecaster(BaseStrategy):
    def prepare_features(self, date: datetime) -> pl.DataFrame:
        # Load all features up to date

    def train_model(self, train_start: datetime, train_end: datetime):
        # Walk-forward split
        # Train LightGBM
        # Save model

    def predict(self, date: datetime) -> pl.DataFrame:
        # Load model
        # Generate predictions

    def generate_signals(self, date: datetime) -> pl.DataFrame:
        # Top 20% predictions = buy signals

    def calculate_ic(self, predictions: np.ndarray, actuals: np.ndarray) -> float:
        # Spearman IC
```

**Model Config:**
```python
lgbm_params = {
    'objective': 'regression',
    'metric': 'rmse',
    'num_leaves': 31,
    'learning_rate': 0.05,
    'feature_fraction': 0.8,
    'bagging_fraction': 0.8,
    'bagging_freq': 5,
    'max_depth': 6,
    'min_data_in_leaf': 50,
}
```

**Expected Performance:**
- IC (Information Coefficient): 0.05-0.08 (good for equity)
- Sharpe: 1.8-2.2
- This strategy should become your best performer!

---

### Week 9-10: Backtesting Framework

#### Backtester (`lib/backtest/engine.py`)

**Core functionality:**
- Simulate strategy execution day-by-day
- Track positions, cash, P&L
- Apply transaction costs
- Calculate performance metrics

**Implementation:**
```python
class Backtester:
    def __init__(self, initial_capital: float = 2000000):  # ₹20L
        self.capital = initial_capital
        self.positions = {}
        self.trades = []

    def run(self, strategy: BaseStrategy, start: datetime, end: datetime) -> BacktestResult:
        # Main backtest loop
        for date in trading_days:
            signals = strategy.generate_signals(date)
            self.execute_trades(signals, date)
            self.update_portfolio(date)

    def calculate_metrics(self) -> dict:
        # Sharpe, max DD, win rate, etc.
```

#### Performance Metrics (`lib/backtest/metrics.py`)

**Metrics to calculate:**
- Sharpe Ratio (annualized)
- Maximum Drawdown
- Win Rate
- Profit Factor
- IC (for GBDT)
- Turnover
- Transaction costs

#### Walk-Forward Validation (`lib/backtest/validation.py`)

**Cross-validation for time series:**
- Train window: 252 days (1 year)
- Test window: 63 days (3 months)
- Roll forward by 63 days
- Prevents overfitting

**Implementation:**
```python
def walk_forward_cv(strategy, data, train_days=252, test_days=63):
    results = []
    for split in generate_splits(data, train_days, test_days):
        train_result = strategy.train(split.train)
        test_result = backtest(strategy, split.test)
        results.append(test_result)
    return aggregate_results(results)
```

---

### Week 11-12: Portfolio Construction

#### Position Sizing (`lib/portfolio/sizing.py`)

**Fractional Kelly Criterion:**
```python
def kelly_position_size(win_rate: float, avg_win: float, avg_loss: float,
                        fraction: float = 0.25) -> float:
    """
    Kelly Criterion with safety factor.
    fraction=0.25 means use 25% of full Kelly (conservative)
    """
    kelly = (win_rate * avg_win - (1 - win_rate) * avg_loss) / avg_win
    return max(0, kelly * fraction)
```

**Adjustments:**
- Volatility scaling: Lower vol = larger size
- Regime scaling: Bull regime = 1.2x, Bear = 0.5x
- Signal confidence: Strong signal = 1.5x, Weak = 0.5x

#### Portfolio Optimizer (`lib/portfolio/optimizer.py`)

**Mean-Variance Optimization (Markowitz):**
```python
import cvxpy as cp

def optimize_portfolio(expected_returns: np.ndarray,
                       cov_matrix: np.ndarray,
                       constraints: dict) -> np.ndarray:
    """
    Maximize Sharpe ratio with constraints.

    Constraints:
    - Max 10% per stock
    - Max 30% per sector
    - Portfolio beta 0.8-1.2
    - Max 40 positions
    """
    n_assets = len(expected_returns)
    weights = cp.Variable(n_assets)

    # Objective: Maximize Sharpe
    ret = expected_returns @ weights
    risk = cp.quad_form(weights, cov_matrix)
    sharpe = ret / cp.sqrt(risk)

    # Constraints
    constraints_list = [
        cp.sum(weights) == 1,  # Fully invested
        weights >= 0,  # Long only
        weights <= 0.10,  # Max 10% per stock
    ]

    problem = cp.Problem(cp.Maximize(sharpe), constraints_list)
    problem.solve()

    return weights.value
```

---

## Database Schema Extensions

### New Tables Needed

```sql
-- Feature storage
CREATE TABLE features.ohlcv_features (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(20) NOT NULL,

    -- Returns
    return_1d NUMERIC(12,6),
    return_5d NUMERIC(12,6),
    return_20d NUMERIC(12,6),
    return_60d NUMERIC(12,6),

    -- Volatility
    volatility_20d NUMERIC(12,6),
    volatility_60d NUMERIC(12,6),

    -- Momentum
    rsi_14 NUMERIC(8,4),
    macd NUMERIC(12,6),
    adx NUMERIC(8,4),

    -- Volume
    volume_ratio_20d NUMERIC(8,4),
    dollar_volume NUMERIC(18,2),

    -- Cross-asset
    usdinr_return_20d NUMERIC(12,6),
    gold_return_20d NUMERIC(12,6),
    vix_level NUMERIC(8,4),

    -- Regime
    regime_bull_prob NUMERIC(5,4),
    regime_bear_prob NUMERIC(5,4),

    PRIMARY KEY (time, symbol)
);

CREATE INDEX idx_features_symbol_time ON features.ohlcv_features(symbol, time DESC);

-- Strategy signals
CREATE TABLE signals.strategy_signals (
    id SERIAL PRIMARY KEY,
    strategy VARCHAR(50) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    signal_date TIMESTAMPTZ NOT NULL,
    signal_type VARCHAR(10) NOT NULL,  -- 'BUY', 'SELL', 'HOLD'
    signal_strength NUMERIC(5,4),  -- 0-1 confidence
    target_price NUMERIC(12,2),
    stop_loss NUMERIC(12,2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_signals_strategy_date ON signals.strategy_signals(strategy, signal_date DESC);

-- Backtest results
CREATE TABLE backtest.results (
    id SERIAL PRIMARY KEY,
    strategy VARCHAR(50) NOT NULL,
    run_date TIMESTAMPTZ NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,

    -- Performance
    total_return NUMERIC(12,6),
    sharpe_ratio NUMERIC(8,4),
    max_drawdown NUMERIC(8,4),
    win_rate NUMERIC(5,4),

    -- Execution
    total_trades INTEGER,
    avg_holding_days NUMERIC(8,2),
    turnover NUMERIC(12,6),
    transaction_costs NUMERIC(12,2),

    -- Config
    config JSONB,

    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## Success Metrics

### Phase 2 Completion Criteria

| Metric | Target | How to Measure |
|--------|--------|----------------|
| **Feature Pipeline** | 100+ features | Count columns in features table |
| **V1 Strategies** | 5 implemented | Code review + unit tests |
| **Backtest Sharpe** | > 1.5 average | Backtest on 2 years data |
| **GBDT IC** | > 0.05 | Spearman correlation |
| **Code Quality** | Tests pass | pytest coverage > 80% |
| **Documentation** | Complete | Each strategy has README |

### Expected Strategy Performance (Backtest)

| Strategy | Sharpe | Max DD | Win Rate | Notes |
|----------|--------|--------|----------|-------|
| Momentum | 1.2-1.5 | -15% | 45-50% | Simple but effective |
| Earnings Surprise | 1.4-1.8 | -12% | 60-65% | High win rate |
| Stat Arb | 1.5-2.0 | -10% | 55-60% | Mean reversion |
| Multi-Factor | 1.3-1.6 | -13% | 50-55% | Diversified |
| **GBDT Forecaster** | **1.8-2.2** | **-11%** | **52-57%** | **Best performer** |

**Portfolio (All strategies combined):**
- Expected Sharpe: **2.0-2.5** (diversification benefit)
- Expected Max DD: **-12%**
- Target Annual Return: **25-35%**

---

## Implementation Order

### Week 5: Foundation
1. ✅ Create `lib/features/` directory structure
2. ✅ Implement `lib/features/price_volume.py` (technical indicators)
3. ✅ Implement `lib/features/cross_asset.py`
4. ✅ Create database schema for features
5. ✅ Write unit tests

### Week 6: Regime & Pipeline
1. ✅ Implement `lib/features/regime.py` (HMM)
2. ✅ Implement `lib/features/pipeline.py` (orchestration)
3. ✅ Generate features for all 2 years of data
4. ✅ Validate no lookahead bias

### Week 7: Simple Strategies
1. ✅ Create `strategies/base.py` (abstract base class)
2. ✅ Implement `strategies/momentum.py`
3. ✅ Implement `strategies/earnings_surprise.py`
4. ✅ Implement `strategies/multi_factor.py`

### Week 8: ML Strategy
1. ✅ Implement `strategies/gbdt_forecaster.py`
2. ✅ Train initial model
3. ✅ Validate IC > 0.05
4. ✅ Tune hyperparameters

### Week 9: Backtesting
1. ✅ Implement `lib/backtest/engine.py`
2. ✅ Implement `lib/backtest/metrics.py`
3. ✅ Run backtests for all 5 strategies
4. ✅ Generate performance reports

### Week 10: Portfolio Construction
1. ✅ Implement `lib/portfolio/sizing.py` (Kelly criterion)
2. ✅ Implement `lib/portfolio/optimizer.py` (mean-variance)
3. ✅ Test combined portfolio performance

### Week 11-12: Refinement
1. ✅ Implement walk-forward validation
2. ✅ Parameter optimization
3. ✅ Risk analysis
4. ✅ Documentation

---

## Files to Create

```
lib/features/
├── __init__.py
├── price_volume.py       # Technical indicators
├── cross_asset.py        # Cross-asset features
├── regime.py             # HMM regime detection
└── pipeline.py           # Feature orchestration

strategies/
├── __init__.py
├── base.py               # Abstract base class
├── momentum.py           # Cross-sectional momentum
├── earnings_surprise.py  # Earnings surprise momentum
├── stat_arb.py          # Statistical arbitrage (PCA)
├── multi_factor.py       # Multi-factor model
└── gbdt_forecaster.py    # GBDT ML forecaster ⭐

lib/backtest/
├── __init__.py
├── engine.py             # Main backtest engine
├── metrics.py            # Performance metrics
└── validation.py         # Walk-forward CV

lib/portfolio/
├── __init__.py
├── sizing.py             # Kelly criterion position sizing
└── optimizer.py          # Mean-variance optimization

workflows/
└── feature_generation.py # Prefect workflow for features

scripts/
├── generate_features.py  # One-time feature generation
├── backtest_strategy.py  # Run backtest for a strategy
└── train_gbdt.py         # Train GBDT model
```

---

## Next Steps (Today)

**Immediate tasks:**
1. ✅ Create feature engineering foundation
2. ✅ Implement technical indicators (RSI, MACD, Bollinger Bands, etc.)
3. ✅ Implement cross-asset features
4. ✅ Test feature generation on sample data

Let's start building! 🚀
