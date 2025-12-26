# INSTITUTIONAL-GRADE TRADING SYSTEM - MASTER PLAN
## Unified V1 (Baseline) + V2 (Enhanced) Architecture

**Target Capital:** ₹20 lakh (scalable design)  
**Target Returns:** 30-35% net XIRR  
**Target Risk:** <12% maximum drawdown  
**Holding Period:** 5-90 days (swing/positional, NO intraday)  

---

## TABLE OF CONTENTS

1. [System Architecture Overview](#system-architecture-overview)
2. [Layer 0: Regime Detection & Asset Allocation](#layer-0-regime-detection--asset-allocation)
3. [Layer 1: Alpha Generation Strategies](#layer-1-alpha-generation-strategies)
4. [Layer 2: Signal Processing & Filters](#layer-2-signal-processing--filters)
5. [Layer 3: Portfolio Construction](#layer-3-portfolio-construction)
6. [Layer 4: Risk Management & Execution](#layer-4-risk-management--execution)
7. [Layer 5: Monitoring & Adaptation](#layer-5-monitoring--adaptation)
8. [Data Requirements & Sources](#data-requirements--sources)
9. [Implementation Roadmap](#implementation-roadmap)
10. [Expected Performance Metrics](#expected-performance-metrics)

---

## SYSTEM ARCHITECTURE OVERVIEW

### Five-Layer Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 5: MONITORING & ADAPTATION                           │
│ - Alpha decay detection                                     │
│ - Strategy correlation monitoring                           │
│ - Performance attribution                                   │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 4: RISK MANAGEMENT & EXECUTION                       │
│ - Position limits & drawdown controls                       │
│ - Dynamic hedging                                           │
│ - Transaction cost optimization                             │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 3: PORTFOLIO CONSTRUCTION                            │
│ - Position sizing                                           │
│ - Portfolio optimization                                    │
│ - Rebalancing logic                                         │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 2: SIGNAL PROCESSING & FILTERS                       │
│ - Entry opportunity cost filters                            │
│ - Cross-strategy correlation analysis                       │
│ - Abstention regime detection                               │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: ALPHA GENERATION (12 Strategies)                  │
│ - Momentum, Value, Quality, Stat Arb, ML-based             │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ Layer 0: REGIME DETECTION & ASSET ALLOCATION              │
│ - Market regime classification                              │
│ - Strategic asset allocation (Equity/Bonds/Gold)            │
└─────────────────────────────────────────────────────────────┘
```

### Design Principles

1. **Multi-Layer Defense**: Each layer adds value and reduces risk
2. **Regime Awareness**: All decisions conditional on market state
3. **Diversification**: 12 uncorrelated alpha strategies
4. **Adaptive**: System learns and adapts (RL, ML, monitoring)
5. **Institutional-Grade**: Techniques used by real quant funds

---

## LAYER 0: REGIME DETECTION & ASSET ALLOCATION

### Purpose
Identify current market regime and set strategic asset allocation to capture opportunities across all market conditions.

### V1 Baseline Approach

**Regime Detection Model:**
- **Model Type:** 4-state Hidden Markov Model (HMM)
- **States:** Bull, Bear, Sideways, Stagflation
- **Input Features (10):**
  - Nifty 50 returns (5d, 20d, 60d)
  - India VIX level and changes
  - Market breadth (% stocks above 200 DMA)
  - FII/DII net flows
  - Yield curve slope (10Y - 2Y G-Sec)
  - USD/INR rate of change
  - Crude oil returns
  - Gold returns

**Asset Allocation by Regime:**

| Regime | Equity | Bonds | Gold | Strategy Focus |
|--------|--------|-------|------|----------------|
| **Bull** | 70-80% | 10-15% | 10-15% | Momentum, Growth, Earnings Surprise |
| **Bear** | 20-30% | 50-60% | 20-25% | Quality, Stat Arb, Defensive |
| **Sideways** | 40-50% | 30-40% | 15-20% | Mean reversion, Stat arb, Range |
| **Stagflation** | 20-30% | 10-20% | 40-50% | Commodities, Export stocks, Gold |

**Limitations:**
- Single model (no ensemble) - single point of failure
- Assumes Markovian transitions (markets have memory)
- Fixed thresholds for allocations
- No uncertainty quantification

### V2 Enhanced Approach

**Ensemble Regime Detection (4 Models):**

| Model | Type | Purpose | Weight |
|-------|------|---------|--------|
| **Model 1** | Hidden Semi-Markov Model (HSMM) | Captures regime duration (bull markets last longer than crashes) | 40% |
| **Model 2** | Dynamic Linear Model (DLM) | Bayesian online updates, uncertainty quantification | 30% |
| **Model 3** | Hierarchical Clustering | Data-driven state discovery (finds rare regimes) | 20% |
| **Model 4** | GARCH Volatility Regime | Separate volatility classification (Low/Normal/High) | 10% |

**Enhanced Features:**
- **Duration Modeling:** HSMM explicitly models how long regimes last (not just state transitions)
- **Uncertainty Quantification:** DLM provides confidence scores (critical for abstention logic)
- **Rare Event Detection:** Clustering finds transient regimes (e.g., 2020 March crash, 2008 crisis)
- **Volatility Overlay:** Separate vol regime for tactical sizing adjustments

**Ensemble Aggregation Logic:**

```
IF all 4 models agree (>80% consensus):
  → High confidence regime call
  → Use full allocation ranges

ELSE IF 2-3 models agree (50-80% consensus):
  → Medium confidence
  → Use conservative allocation (move toward 40-40-20 balance)

ELSE IF major disagreement (<50% consensus):
  → ABSTENTION MODE (see below)
  → Reduce equity to 30%, increase bonds/cash
```

**Formal Abstention Regime (NEW in V2):**

**When to NOT Trade (7 Triggers):**

1. **Low Regime Confidence:** Ensemble agreement <40%
2. **Fresh Regime Transition:** <5 days since regime change
3. **Extreme Volatility Spike:** VIX >1.5x median
4. **Known Event Risk:** Budget week, RBI policy, Fed decision
5. **Correlation Surge:** Average stock correlation >0.85
6. **Liquidity Drought:** Bid-ask spreads >2x normal
7. **Model Disagreement:** 3+ models giving conflicting signals

**Abstention Actions:**
- **Partial Abstention:** 30% equity, 60% bonds, 10% gold
- **Full Abstention:** 100% liquid funds
- **Duration:** Minimum 5 days, maximum 30 days (force re-evaluation)

**Impact:**
- Avoid 5-10 major drawdowns per year
- Expected Sharpe improvement: 2.0 → 2.5 (+25%)
- Expected max DD reduction: -15% → -10%

### Multi-Asset Framework Rationale

**Why Not Equity-Only:**

| Metric | Equity-Only | Multi-Asset (60/30/10) | Improvement |
|--------|-------------|------------------------|-------------|
| CAGR | 12% | 10.5% | -12.5% |
| Volatility | 18% | 11% | -39% |
| Sharpe Ratio | 0.67 | 0.95 | +42% |
| Max Drawdown | -38% | -22% | -42% |
| Recovery Time | 18 months | 8 months | -56% |

**Key Insight:** Lower returns but MUCH better risk-adjusted performance and faster recovery.

**Asset Classes & Implementation:**

| Asset | Instruments | Allocation Range | Rationale |
|-------|-------------|------------------|-----------|
| **Equity** | Nifty 50/Next 50 stocks, ETFs | 20-80% | Primary alpha source |
| **Bonds** | 10Y G-Sec, Corporate Bond ETFs, Debt MFs | 10-60% | Capital preservation, carry |
| **Gold** | Gold ETFs, Sovereign Gold Bonds | 10-50% | Inflation hedge, crisis alpha |
| **Cash** | Liquid funds, Overnight funds | 0-10% | Liquidity buffer |

### Phase Assignment

| Component | V1 Phase | V2 Phase | Priority |
|-----------|----------|----------|----------|
| Basic HMM regime detection | Phase 1 | - | P0 |
| Static asset allocation | Phase 1 | - | P0 |
| HSMM regime detection | - | Phase 3 | P1 |
| DLM Bayesian updates | - | Phase 3 | P1 |
| Clustering rare regimes | - | Phase 4 | P2 |
| GARCH volatility regime | - | Phase 3 | P1 |
| Abstention logic | - | Phase 2 | P0 |
| Ensemble aggregation | - | Phase 3 | P1 |

---

## LAYER 1: ALPHA GENERATION STRATEGIES

### Strategy Portfolio Overview

**Design Principles:**
1. **Diversification:** 12 strategies across different alpha sources
2. **Low Correlation:** Strategies should work in different regimes
3. **Scalability:** Each strategy can handle ₹20L-₹1Cr allocation
4. **Institutional Techniques:** Used by real hedge funds/quant firms

### Strategy 1: Cross-Sectional Momentum

**V1 Baseline:**
- **Alpha Source:** Stocks with high past returns outperform (momentum effect)
- **Lookback Period:** Fixed 6 months (120 trading days)
- **Logic:** Rank stocks by 6-month returns, buy top 20%, short/avoid bottom 20%
- **Rebalance:** Monthly
- **Expected Alpha:** 8-12% annual
- **Expected Sharpe:** 1.0-1.5
- **Risk:** Momentum crashes (2009, 2020 March) when crowded trades unwind

**V2 Enhancements:**
- **Dynamic Lookback Optimization:** Test 3M, 6M, 9M, 12M on rolling validation set, pick best
- **Momentum Crash Detection:** Monitor momentum factor drawdown; reduce size 70% if DD >-15%
- **Dead Cat Bounce Filter:** Exclude stocks that fell >20% then bounced >5% (value traps, not reversals)
- **Expected Alpha:** 10-14% annual (+2-4%)
- **Crash Protection:** Reduces largest drawdowns from -25% to -12%

**Data Requirements:**
- Daily OHLCV (free: NSE Bhav Copy)
- 10 years history for validation

**Phase:** V1=Phase 2, V2 enhancements=Phase 3

---

### Strategy 2: Variance Risk Premium (VRP) Harvesting

**V1:** Not included

**V2 New Addition:**
- **Alpha Source:** Implied volatility (from options) consistently > realized volatility
- **Used By:** Volaris, AQR, Acadian Asset Management
- **Logic:** 
  - Calculate IV from ATM options
  - Forecast realized volatility using GARCH
  - If IV² - RV² > 5%, volatility is overpriced → underweight stock
  - If IV² - RV² < -2%, volatility is cheap → overweight stock
- **Universe:** Nifty 50 (only liquid stocks with active options)
- **Expected Alpha:** 8-12% annual
- **Expected Sharpe:** 1.5-2.0 (low correlation with equity markets)

**Data Requirements:**
- Options chain (free: NSE website, scraped daily)
- Daily returns for GARCH estimation

**Rationale:** VRP is well-documented, persistent anomaly in all markets. India has wide IV-RV spreads (higher than US).

**Phase:** V2=Phase 3

---

### Strategy 3: Statistical Arbitrage (PCA + Mean Reversion)

**V1 Baseline:**
- **Alpha Source:** Stock prices deviate from factor model, then mean-revert
- **Method:**
  - Run PCA on stock returns → extract 5 common factors
  - Calculate residuals = actual returns - factor model predictions
  - Trade residuals when >2σ from mean
- **Hold Period:** 10-20 days
- **Expected Alpha:** 10-15% annual (market-neutral)
- **Expected Sharpe:** 1.2-1.8

**V2 Enhancements:**
- **Dynamic Half-Life Calculation:** Measure mean-reversion speed
  - If half-life >30 days, skip this stock (too slow to revert)
  - If half-life <10 days, increase position size (faster reversion)
- **Augmented Dickey-Fuller Test:** Statistically test for stationarity (only trade if p<0.05)
- **Expected Impact:** Reduce false signals by 40%, increase Sharpe to 1.8-2.5

**Data Requirements:**
- Daily returns for 200+ stocks
- 252 trading days minimum (1 year)

**Phase:** V1=Phase 2, V2 enhancements=Phase 3

---

### Strategy 4: Liquidity Provision (Market-Making Lite)

**V1:** Not included

**V2 New Addition:**
- **Alpha Source:** Capture bid-ask spread by providing liquidity
- **Used By:** Citadel Securities, Virtu Financial (scaled down for retail)
- **When to Use:** Only in Sideways regimes (range-bound markets)
- **Logic:**
  - Place limit buy orders at bid + ₹0.10
  - Place limit sell orders at ask - ₹0.10
  - Capture ~60% of spread when both fill
- **Universe:** Nifty 50 (only when spread >10 bps)
- **Expected Alpha:** 5-8% annual (only works 40% of time in sideways markets)
- **Expected Sharpe:** 2.0-3.0 (very consistent when active)
- **Risk:** Adverse selection (buying right before crash)
  - Mitigation: Stop-loss at -2% below entry

**Data Requirements:**
- Level 1 order book (bid/ask prices)
- Can use broker API during trading hours

**Phase:** V2=Phase 4 (optional, lower priority)

---

### Strategy 5: Earnings Surprise Momentum (PEAD)

**V1 Baseline:**
- **Alpha Source:** Post-Earnings Announcement Drift
- **Logic:** Stocks that beat earnings estimates drift upward for 20-30 days
- **Entry Trigger:** Actual EPS/Revenue > Consensus by >5%
- **Hold Period:** 20-30 days
- **Expected Alpha:** 8-12% annual
- **Expected Win Rate:** 60-65%

**V2 Enhancements:**
- **Sentiment Confirmation:** Add NLP analysis of earnings call transcripts
  - Only enter if surprise >5% AND sentiment score >0.3
  - Use FinBERT model (free, open-source)
- **Catalyst Freshness Filter:** 
  - Only enter if <3 days since earnings (PEAD effect strongest early)
  - Skip if >20 days (effect fades)
- **Expected Alpha:** 12-16% annual (+4%)
- **Expected Win Rate:** 65-70% (+5%)

**Data Requirements:**
- Earnings announcements (free: NSE/BSE)
- Consensus estimates (₹3.5k/year: Trendlyne Lite, or scrape MoneyControl)
- News/transcripts (free: company websites, Google News)

**Phase:** V1=Phase 2, V2 enhancements=Phase 2

---

### Strategy 6: Analyst Estimate Revision Momentum

**V1 & V2 (No Major Changes):**
- **Alpha Source:** Upward estimate revisions predict outperformance
- **Logic:** Track weekly changes in consensus EPS/revenue estimates
  - Buy stocks with >10% upward revision in 4 weeks
  - Sell/avoid stocks with >10% downward revision
- **Hold Period:** 30-45 days
- **Expected Alpha:** 8-12% annual
- **Expected Win Rate:** 62-68%

**Data Requirements:**
- Analyst estimates (₹3.5k/year: Trendlyne Lite, or scrape)
- Weekly updates

**Phase:** V1=Phase 2, V2=Phase 2

---

### Strategy 7: Quality + Value + Momentum Factor Combo

**V1 & V2 (No Major Changes):**
- **Alpha Source:** Multi-factor investing
- **Factors:**
  - Quality: High ROE (>20%), Low Debt/Equity (<0.5)
  - Value: Low P/E (<15), Low P/B (<3)
  - Momentum: Positive 6-month returns
- **Logic:** Score stocks on each factor, combine with equal weights
- **Rebalance:** Monthly (low turnover)
- **Expected Alpha:** 8-12% annual
- **Expected Win Rate:** 58-62%

**Data Requirements:**
- Fundamental data (free: Screener.in scraping or BSE)
- Quarterly updates sufficient

**Phase:** V1=Phase 2, V2=Phase 2

---

### Strategy 8: Factor Timing (Not Just Factors)

**V1:** Not included

**V2 New Addition:**
- **Alpha Source:** Predict WHEN each factor (value, momentum, quality, low-vol, size) works best
- **Used By:** AQR Capital, Research Affiliates
- **Logic:**
  - Map macro conditions to factor performance
  - Examples:
    - Value works best when: Interest rates rising, Inflation high, Regime=Recovery
    - Momentum works best when: Regime=Bull, Volatility=Low, Breadth=Expanding
    - Quality works best when: Regime=Bear, Volatility=High, Credit spreads=Widening
  - Tilt portfolio toward factors with favorable conditions
- **Expected Alpha:** 10-15% annual
- **Expected Sharpe:** 1.5-2.0

**Data Requirements:**
- Factor returns (can compute from stock data)
- Macro indicators (free: RBI, FRED for US data)

**Phase:** V2=Phase 3

---

### Strategy 9: GBDT Multi-Horizon Forecaster ⭐ CORE ML ENGINE

**V1 Baseline:**
- **Alpha Source:** Machine learning predictions of stock returns
- **Model:** LightGBM (Gradient Boosted Decision Trees)
- **Why GBDT > Deep Learning:**
  - Faster training (minutes vs hours)
  - Data efficient (10k samples vs 100k+)
  - Better on tabular data (empirically proven)
  - Interpretable (SHAP values show feature importance)
  - Industry standard (Two Sigma, Citadel, WorldQuant use heavily)
- **Features:** 300+ features across:
  - Price/Volume: Returns, volatility, technical indicators
  - Fundamentals: Valuation, profitability, growth, quality
  - Analyst data: Estimates, revisions, ratings
  - Sentiment: News sentiment, earnings call tone
  - Cross-asset: Nifty, USD/INR, crude, VIX
  - Regime: Current market state
- **Targets:** Predict 5-day, 30-day, 60-day returns (cross-sectional ranking)
- **Training:** Walk-forward cross-validation, quarterly retrain
- **Expected IC (Information Coefficient):** 0.05-0.10
- **Expected Alpha:** 12-18% annual
- **Sharpe:** 1.5-2.0

**V2 Enhancements:**
- **Online Learning:** Update model weekly (not quarterly) with new data
  - Faster adaptation to regime changes
- **IC Monitoring:** Track IC weekly, trigger retrain if drops below 0.05 for 2 weeks
- **SHAP Analysis:** Ensure top features make economic sense (catch overfitting)

**Data Requirements:**
- All data sources (OHLCV, fundamentals, sentiment, cross-asset)
- 10 years history for training
- Daily/weekly updates for prediction

**Phase:** V1=Phase 2 (CRITICAL), V2 enhancements=Phase 3

---

### Strategy 10: GBDT Event-Driven Predictor

**V1 & V2 (Minor Changes):**
- **Alpha Source:** Predict stock moves around events (earnings, M&A, buybacks, management changes)
- **Model:** LightGBM with event-specific features
  - Earnings: Surprise magnitude, pre-event momentum, sentiment
  - M&A: Deal size, premium, sector
  - Buybacks: Size, timing, valuation
- **Data:** ~10k historical events (sufficient for GBDT)
- **Expected Alpha:** 10-15% annual
- **Hold Period:** Event-dependent (5-30 days)

**Phase:** V1=Phase 2, V2=Phase 2

---

### Strategy 11: Cross-Asset Signals

**V1 Baseline:**
- **Alpha Source:** Relationships between asset classes and Indian sectors
- **Static Correlations:**
  - USD/INR → IT stocks (weak INR = higher export realizations)
  - Crude Oil → OMCs (positive), Aviation (negative)
  - US Tech (NASDAQ) → India IT (lead-lag, US leads by 1 day)
- **Expected Alpha:** 3-5% annual

**V2 Enhancements:**
- **Dynamic Conditional Correlation (DCC-GARCH):**
  - Correlations are NOT constant (break during risk-off events)
  - Model time-varying correlations
  - Only trade when correlation is >0.5 (active regime)
- **Sector-Specific Models:**
  - Pharma: USD/INR + US FDA approvals + COVID waves
  - Auto: Crude (inverse) + Rural demand (monsoon) + Steel prices
  - Real Estate: Interest rates (inverse) + Liquidity
- **Expected Alpha:** 5-8% annual (+2-3%)

**Data Requirements:**
- Cross-asset data (free: Yahoo Finance for USD/INR, crude, gold, NASDAQ)
- Sector indices (free: NSE sector indices)

**Phase:** V1=Phase 2, V2 enhancements=Phase 3

---

### Strategy 12: Volatility Breakout

**V1 & V2 (No Major Changes):**
- **Alpha Source:** Low volatility compression followed by expansion
- **Logic:** 
  - Identify stocks with ATR (Average True Range) at 6-month lows
  - Wait for breakout with volume surge (>2x average)
  - Enter with tight stops (2x ATR), targets (3x ATR)
- **Expected Alpha:** 3-5% annual
- **Win Rate:** 45-50% (low win rate but good risk/reward)

**Phase:** V1=Phase 2, V2=Phase 2

---

### Strategy Summary Table

| # | Strategy | Type | V1 Alpha | V2 Alpha | Sharpe | Phase | Priority |
|---|----------|------|----------|----------|--------|-------|----------|
| 1 | Cross-Sectional Momentum | Trend | 8-12% | 10-14% | 1.0-1.5 | 2/3 | P0 |
| 2 | VRP Harvesting | Options | - | 8-12% | 1.5-2.0 | 3 | P1 |
| 3 | Statistical Arbitrage | Market-Neutral | 10-15% | 12-18% | 1.8-2.5 | 2/3 | P0 |
| 4 | Liquidity Provision | Market-Making | - | 5-8% | 2.0-3.0 | 4 | P2 |
| 5 | Earnings Surprise | Event | 8-12% | 12-16% | 1.2-1.8 | 2/2 | P0 |
| 6 | Analyst Revisions | Fundamental | 8-12% | 8-12% | 1.3-1.7 | 2/2 | P0 |
| 7 | Multi-Factor | Factor | 8-12% | 8-12% | 1.2-1.6 | 2/2 | P1 |
| 8 | Factor Timing | Factor | - | 10-15% | 1.5-2.0 | 3 | P1 |
| 9 | GBDT Multi-Horizon | ML | 12-18% | 12-18% | 1.5-2.0 | 2/3 | P0 |
| 10 | GBDT Event-Driven | ML | 10-15% | 10-15% | 1.4-1.9 | 2/2 | P1 |
| 11 | Cross-Asset Signals | Macro | 3-5% | 5-8% | 1.0-1.5 | 2/3 | P1 |
| 12 | Volatility Breakout | Technical | 3-5% | 3-5% | 0.8-1.2 | 2/2 | P2 |

**Total Expected Alpha:** 35-45% gross (before costs)

---

## LAYER 2: SIGNAL PROCESSING & FILTERS

### Purpose
Filter raw strategy signals to avoid "too late" entries, crowded trades, and low-quality opportunities.

### 2A: Entry Opportunity Cost Filters

**The Problem:**
- Model signals "BUY" on a stock that already ran up 50% → poor risk/reward
- Naive signal following → 40% of entries are sub-optimal

**V1 Baseline: 5-Stage Static Filter System**

**Filter 1: Price Position**
- IF stock is >90% of 52-week range → Reduce size by 50%
- IF stock is >90% of 20-day range → Skip entry
- **Rationale:** Near highs = limited upside, high risk

**Filter 2: Momentum Maturity**
- Calculate days since trend started
- IF trend age >150 days → Skip (late-stage exhaustion risk)
- IF trend age <30 days → Full size (early-stage, room to run)

**Filter 3: Catalyst Timing**
- For earnings surprise signals:
  - IF >20 days since earnings → Skip (PEAD effect faded)
  - IF <3 days since earnings → Enter (fresh catalyst)

**Filter 4: Risk-Reward Asymmetry**
- Calculate predicted upside / expected downside ratio
- IF R/R ratio <1.5 → Skip
- IF R/R ratio >2.0 → Full size

**Filter 5: Relative Opportunity Ranking**
- Rank all current signals by score/conviction
- IF stock is not in top 20% → Skip
- **Rationale:** Limited capital, take only best opportunities

**Expected Impact (V1):**
- Trade count: 500/year → 300/year (40% filtered out)
- Win rate: 56% → 64% (+8%)
- Sharpe: 1.2 → 1.6 (+33%)

**V2 Enhancement: ML-Based Dynamic Thresholds**

**Problem with Static Filters:**
- Fixed threshold (90% of 52W high) doesn't adapt
- In strong bull markets, stocks stay at highs for months (would skip good trades)
- In bear markets, 50% of range might be "too high"

**Solution: Train ML Classifier**
- **Target:** Binary (1 = bad entry that led to <5% return or >10% drawdown, 0 = good entry)
- **Features:** All standard features + entry timing features + regime state
- **Model:** LightGBM (binary classification)
- **Output:** Probability that this entry will be bad
- **Action:**
  - IF prob(bad entry) >60% → Skip
  - IF prob(bad entry) 40-60% → Reduce size 50%
  - IF prob(bad entry) <40% → Full size

**Training Data:**
- Historical entries + outcomes (last 3 years)
- Walk-forward validation (never train on future data)

**Expected Impact (V2):**
- Filter precision: 70% → 85%
- Fewer false positives (skipping good trades): 30% → 15%
- Win rate: 64% → 68% (+4% over V1)

**Phase:** V1 filters=Phase 2, V2 ML filters=Phase 3

---

### 2B: Cross-Strategy Correlation & Crowding Detection

**V1:** Not included

**V2 New Addition:**

**The Problem:**
- 5 strategies all signal BUY on Reliance
- Is this high conviction or crowding (everyone chasing same trade)?

**Solution: Correlation Matrix Analysis**

**Step 1: Calculate Pairwise Strategy Correlations**
- Get signals from all strategies (vector of scores for all stocks)
- Compute correlation matrix
- Flag if any pair has correlation >0.7

**Step 2: Adjust Position Sizes Based on Agreement**

**Scenario A: High Agreement (>70%) + High Correlation (>0.5)**
- **Interpretation:** CROWDING (all strategies seeing same thing)
- **Action:** Reduce size by 50%
- **Reason:** Crowded trades prone to sudden reversals

**Scenario B: High Agreement (>70%) + Low Correlation (<0.5)**
- **Interpretation:** GENUINE CONVICTION (different strategies, same conclusion)
- **Action:** Increase size by 50%
- **Reason:** Multiple independent signals = high confidence

**Scenario C: Low Agreement (<30%)**
- Check IC (Information Coefficient) of signaling strategy
- IF IC >0.06 → Trust the niche signal (1.0x size)
- IF IC <0.06 → Skeptical (0.5x size)

**Expected Impact:**
- Avoid crowded trades: 20-30% of signals
- Amplify high-conviction signals: 15-20% of signals
- Sharpe improvement: +0.2

**Phase:** V2=Phase 3

---

### 2C: Abstention Regime (Covered in Layer 0)

Cross-reference with Layer 0 abstention logic - this feeds into signal processing.

**Phase:** V2=Phase 2

---

## LAYER 3: PORTFOLIO CONSTRUCTION

### Purpose
Convert strategy signals into optimal portfolio weights, considering correlations, constraints, and transaction costs.

### V1 Baseline Approach

**Optimization Method:**
- **Algorithm:** Mean-Variance Optimization (Markowitz) with risk parity tilt
- **Solver:** Quadratic programming (CVXPY library)
- **Objective:** Maximize Sharpe ratio subject to constraints

**Constraints:**
- Maximum 10% per stock
- Maximum 30% per sector
- Portfolio beta: 0.8-1.2 (roughly market-neutral to slight beta tilt)
- Maximum 40 positions (concentration, avoid over-diversification)

**Position Sizing:**
- **Base:** Fractional Kelly Criterion (0.25x full Kelly)
  - Kelly fraction = (win_rate × avg_win - (1-win_rate) × avg_loss) / avg_win
  - Use 25% of Kelly to reduce volatility
- **Adjustments:**
  - Volatility scaling: Higher vol stocks get smaller positions
  - Entry filter multipliers: Reduce if near highs, late-stage trend
  - Regime adjustment: Reduce all equity in bear/uncertain regimes

**Rebalancing:**
- **Frequency:** Weekly (balance freshness vs turnover)
- **Threshold:** Only rebalance if:
  - Signal conviction changed by >20%, OR
  - Stop-loss or profit target hit, OR
  - Regime changed

**Limitations:**
- Mean-variance assumes returns are i.i.d. (they're not - regimes change)
- Doesn't explicitly optimize for transaction costs
- Fixed weekly rebalancing (not adaptive)

### V2 Enhanced Approach

**Reinforcement Learning Portfolio Optimization (PPO)**

**Why RL > Traditional Optimization:**
- RL learns from sequences (captures regime transitions)
- RL handles non-stationary distributions (market regimes change)
- RL can optimize for transaction costs, slippage, and other real-world frictions
- RL adapts to changing correlations automatically

**PPO (Proximal Policy Optimization) Setup:**

**State Space (What RL Agent Sees):**
- Current portfolio weights (N stocks)
- Stock features (returns, vol, fundamentals, ML scores) for each stock
- Regime state (bull/bear/sideways/etc)
- Current drawdown level
- Days since last rebalance

**Action Space (What RL Agent Does):**
- Desired portfolio weights (continuous, 0-1 for each stock, sum to 1)

**Reward Function:**
- Primary: Sharpe ratio (rolling 20-day)
- Penalty: Transaction costs (turnover × 0.15%)
- Penalty: Excessive concentration (if any stock >15%)
- Bonus: Low drawdown (if staying within -5%)

**Training:**
- Historical data: 2015-2024 (multiple regimes)
- Walk-forward validation: Train on Year 1-5, validate on Year 6, etc.
- 100,000 timesteps (takes ~8 hours on CPU)

**Expected Benefits:**
- 30% faster regime adaptation (adjusts weights within 3-5 days vs 1-2 weeks)
- Automatic transaction cost optimization (reduces turnover by ~25%)
- Sharpe improvement: 2.0 → 2.3

**Fallback:** If RL training fails or performs poorly in validation, fall back to V1 mean-variance.

**Phase:** V1=Phase 2, V2 RL=Phase 3

---

### Transaction Cost Optimization (V2)

**Problem:**
- Daily rebalancing: Fresh signals but 5-7% annual costs
- Weekly rebalancing: Moderate costs (3-4%) but some staleness
- Monthly rebalancing: Low costs (1-2%) but very stale signals

**Optimal frequency depends on:**
- Alpha decay rate (how fast do signals lose predictive power)
- Current transaction costs
- Market regime (trade more in bull, less in bear/sideways)

**Solution: Dynamic Rebalancing via PuLP Optimization**

**Decision Variables:**
- Binary: Rebalance on day t? (0/1 for next 30 days)

**Objective:**
- Maximize: (Cumulative alpha captured - Transaction costs)

**Constraints:**
- Rebalance at least once per week (don't go stale)
- No more than 2 rebalances in 3 days (avoid excessive churn)
- Must rebalance if stop-loss or regime change

**Expected Output:**
- Typical schedule: Rebalance on days [0, 5, 10, 14, 19, 24, 28]
- ~2x per week (vs fixed weekly)

**Expected Impact:**
- Reduce annual turnover: 800% → 600%
- Cost savings: 1.2% of portfolio (~₹24k on ₹20L)
- Maintain 95% of alpha

**Phase:** V2=Phase 3

---

## LAYER 4: RISK MANAGEMENT & EXECUTION

### Purpose
Protect capital through position limits, hedging, drawdown controls, and optimal execution.

### 4A: Position Limits & Constraints

**Hard Limits (V1 & V2):**

| Level | Limit | Rationale |
|-------|-------|-----------|
| **Single Stock** | Max 10% (₹2L on ₹20L) | Avoid concentration risk |
| **Sector** | Max 30% (₹6L) | Sector-specific shocks (IT crash, banking crisis) |
| **Strategy** | Max 40% (₹8L) | No single strategy dominates |
| **Cash Minimum** | Min 5% (₹1L) | Liquidity buffer for opportunities or margin calls |
| **Maximum Positions** | 40 stocks | Avoid over-diversification (diminishing returns) |

**Phase:** Phase 1 (critical, must implement early)

---

### 4B: Drawdown Controls

**V1 & V2 (Same Logic):**

| Drawdown Level | Action |
|----------------|--------|
| **-5%** | Alert, review positions, tighten stop-losses by 20% |
| **-8%** | Reduce equity exposure by 30%, move to bonds/cash |
| **-10%** | Reduce equity by 50%, activate index hedges (buy Nifty puts or futures) |
| **-12%** | EMERGENCY STOP - Liquidate to 70% cash, full review required before resuming |

**Daily/Weekly Limits:**
- **Max Daily Loss:** -1.5% (₹30k on ₹20L) → Halt trading for the day
- **Max Weekly Loss:** -4% (₹80k) → Reduce exposure 50%, review

**VaR (Value at Risk) Monitoring:**
- **95% VaR:** Should be <2.5% of portfolio (₹50k)
- If VaR exceeds target → Reduce positions or add hedges

**Phase:** Phase 1 (critical safeguard)

---

### 4C: Dynamic Hedging

**V1 Baseline: Static Hedge Ratios**

**Hedging Triggers:**

| Trigger | Hedge Ratio | Instrument |
|---------|-------------|------------|
| Portfolio beta >1.3 | 30-50% | Short Nifty futures |
| VIX spike (+50% in 5 days) | 40-50% | Buy Nifty puts or put spreads |
| Regime uncertainty (ensemble agreement <60%) | 20-30% | Protective puts |
| Known events (Budget, Fed) | 30% | Put spreads (cost-efficient) |
| Correlation surge (>0.8) | 40% | Index futures |

**Hedging Instruments:**

| Instrument | Pros | Cons | Cost |
|------------|------|------|------|
| **Index Futures (Nifty/BankNifty)** | Liquid, no decay, precise | Margin required, daily M2M | 0.05% per trade |
| **Protective Puts** | Asymmetric payoff (limited loss) | Theta decay (~1-2%/month) | 1.5-2.5% per month |
| **Put Spreads** | 33% cheaper than puts | Capped protection | 0.5-1% per month |
| **Tail Risk Puts** | Deep OTM (18-20% OTM) | Lottery tickets (expire worthless 90% of time) | 1.2% annual |

**V2 Enhancement: RL-Based Dynamic Hedge Ratios (SAC)**

**Problem with Static Ratios:**
- Fixed 30-50% hedging is suboptimal
- Should hedge more when:
  - VIX spiking rapidly
  - Regime very uncertain
  - Portfolio approaching drawdown limit
  - Multiple strategies failing simultaneously
- Should hedge less when:
  - Strong bull regime
  - Low volatility
  - Far from drawdown limits

**Solution: SAC (Soft Actor-Critic) Reinforcement Learning**

**State Space:**
- Portfolio beta
- VIX level and rate of change
- Regime confidence score
- Current drawdown
- Cost of hedging (put premium or futures margin)

**Action Space:**
- Hedge ratio (continuous, 0% to 60%)
- Never hedge >60% (defeats purpose of being in market)

**Reward Function:**
- Maximize: Sharpe ratio after hedging costs
- Penalty: Large drawdowns (exponential penalty if DD approaching -12%)
- Penalty: Excessive hedging costs (if hedging every day, too expensive)

**Expected Impact:**
- Max drawdown reduction: -12% → -9%
- Hedging cost optimization: -2.5%/year → -1.2%/year (60% savings!)
- More efficient capital usage (hedge only when really needed)

**Fallback:** If RL model fails validation, use V1 static rules.

**Phase:** V1=Phase 2, V2 RL hedging=Phase 4

---

### 4D: Execution Optimization

**Slippage Sources:**
- **Bid-ask spread:** 0.05-0.15% per trade (wider for less liquid stocks)
- **Market impact:** Moving the market by placing large orders
- **Timing:** Market orders vs limit orders

**V1 & V2 Execution Strategy:**

**For Small Orders (<₹50k per stock):**
- **Market orders acceptable** (slippage ~0.10%)
- Execute immediately

**For Medium Orders (₹50k-₹2L per stock):**
- **Limit orders at mid-price or better**
- Accept 5-10% non-fill rate (revisit if not filled in 30 min)
- If urgent (stop-loss), use market order

**For Large Orders (>₹2L per stock, rare at ₹20L scale):**
- **VWAP/TWAP algorithms** (spread order over 30-60 minutes)
- Reduce market impact
- Broker APIs usually provide algo orders

**Liquidity Filters:**
- Only trade stocks where position size <1% of average daily volume
- For ₹20L portfolio with 10% max position (₹2L), need stocks with ₹200L+ daily volume

**Expected Slippage:**
- Conservative estimate: 0.15% per trade
- With 600% annual turnover (30 round-trips/year): 0.15% × 30 = 4.5% annual cost

**Phase:** Phase 2

---

## LAYER 5: MONITORING & ADAPTATION

### Purpose
Continuously monitor strategy performance, detect alpha decay, and adapt system to changing market conditions.

### 5A: Alpha Decay Detection & Auto-Kill

**V1 Baseline: Manual IC Monitoring**
- Calculate Information Coefficient (IC) monthly
- IC = correlation between predictions and actual returns
- If IC <0.05 for 2 months → Manual review, consider killing strategy

**V2 Enhancement: Automated Decay Detection**

**Multi-Dimensional Monitoring (Weekly):**

**Test 1: IC Trend**
- Calculate rolling 12-week IC
- Fit linear trend
- If slope <-0.001 and p-value <0.05 → IC is declining (warning)

**Test 2: Absolute IC Level**
- 4-week average IC
- If IC <0.05 → Warning
- If IC <0.03 → KILL STRATEGY (automated)

**Test 3: IC Volatility**
- Standard deviation of IC over 12 weeks
- If IC std >0.08 → Erratic, unreliable (warning)

**Test 4: Losing Streaks**
- Track consecutive losing trades
- If >7 consecutive losses → Warning (likely not random)

**Test 5: Strategy-Specific Checks**
- **Momentum:** If momentum factor DD >-15%, pause strategy
- **Stat Arb:** If mean-reversion half-life >30 days, pause
- **Earnings Surprise:** If PEAD drift magnitude <0.02 (used to be 0.05+), investigate

**Automated Actions:**
- **Warning (IC 0.03-0.05):** Reduce allocation by 50%, increase monitoring to daily
- **Kill (IC <0.03):** Stop new signals, liquidate positions over 5 days (avoid slippage), send alert

**Expected Impact:**
- Avoid 3-6 months of losses when strategies die
- Faster capital reallocation to working strategies
- Sharpe improvement: +0.3

**Phase:** V1 manual=Phase 2, V2 automated=Phase 3

---

### 5B: Performance Attribution

**V1 & V2 (Same):**

**Track Returns by Source:**
- Asset allocation returns (Layer 0)
- Strategy-specific returns (Layer 1)
- Regime impact (did regime detection help?)
- Filter impact (did entry filters help?)
- Execution costs (slippage, commissions)

**Monthly Report:**
- Which strategies contributed most to returns?
- Which strategies lost money?
- Was alpha from stock selection or market timing?
- How much did hedging cost vs protect?

**Phase:** Phase 3

---

### 5C: Regime Transition Monitoring

**V1 & V2 (V2 Enhanced):**

**What to Monitor:**
- Days in current regime
- Ensemble agreement score (V2 only)
- Probability of regime change in next 5 days

**Actions on Transition:**
- Trigger portfolio rebalance within 1-2 days
- Adjust hedges based on new regime
- Activate/deactivate regime-specific strategies
  - Example: Turn off liquidity provision if leaving sideways regime

**Phase:** Phase 2 (critical for adaptation)

---

### 5D: System Health Dashboard

**Key Metrics to Monitor Daily:**

| Metric | Target | Alert If |
|--------|--------|----------|
| **IC (4-week avg)** | >0.05 | <0.03 |
| **Sharpe (rolling 60-day)** | >1.5 | <1.0 |
| **Current Drawdown** | <-5% | <-8% |
| **VaR (95%)** | <2.5% | >3.5% |
| **Portfolio Beta** | 0.8-1.2 | <0.6 or >1.4 |
| **Data Pipeline Uptime** | 99%+ | <95% |
| **Execution Slippage** | <0.20% | >0.30% |

**Phase:** Phase 2

---

## DATA REQUIREMENTS & SOURCES

### Free Data Sources (₹0/year)

| Data Type | Source | Method | Coverage | Update Frequency |
|-----------|--------|--------|----------|------------------|
| **Daily OHLCV** | NSE Bhav Copy | Download CSV | Nifty 500 | Daily, 6 PM |
| **Fundamentals** | Screener.in | Web scraping | All listed stocks | Quarterly |
| **Corporate Actions** | BSE/NSE Announcements | API/scraping | All stocks | Real-time |
| **Earnings Results** | NSE/BSE | Scraping | All stocks | Quarterly |
| **News** | Google News | GNews library | General | Real-time |
| **Sentiment** | Hugging Face (FinBERT) | Local model | From news text | On-demand |
| **Options Chain** | NSE | Scraping | Nifty, BankNifty, Nifty50 stocks | Daily, 3:30 PM |
| **Cross-Asset** | Yahoo Finance India | yfinance library | USD/INR, Crude, Gold, VIX, US indices | Daily |
| **Macro Data** | RBI, FRED | APIs | Interest rates, inflation, etc. | Monthly |

**Total Cost: ₹0**

### Minimal Paid Data (Optional, ₹3.5k/year)

| Data Type | Source | Cost | Use Case | Priority |
|-----------|--------|------|----------|----------|
| **Analyst Estimates** | Trendlyne Lite | ₹3,500/year | Consensus EPS/Revenue | P1 (Can scrape MoneyControl for free but inconsistent) |

**Alternative:** Scrape MoneyControl for estimates (free but requires more work)

**Total Recommended Budget: ₹0-₹3,500/year**

### Data Infrastructure

**Storage:**
- **Raw Data:** Parquet files (partitioned by year/month) for efficiency
- **Feature Store:** PostgreSQL (structured queries, point-in-time correctness)
- **Model Artifacts:** Versioned binaries (MLflow tracking)

**Point-in-Time Correctness:**
- CRITICAL: Never use future data (survivorship bias, look-ahead bias)
- Example: When backtesting 2018, only use data available as of 2018 (no restated financials from 2020)

**Data Quality Checks (Daily):**
- Completeness: Are all stocks present?
- Reasonableness: Any prices >50% from yesterday? (likely error)
- Consistency: Do fundamentals match across sources?
- Corporate actions: Adjust for splits, bonuses, dividends

**Phase:** Phase 1 (foundation)

---

## IMPLEMENTATION ROADMAP

### Phase 1: Foundation & Data (Weeks 1-4)

**Deliverables:**
- [ ] Data pipeline (NSE Bhav Copy → PostgreSQL)
- [ ] 10-year historical backfill (2015-2024)
- [ ] Universe definition (Nifty 200 with liquidity filters)
- [ ] Basic regime detection (HMM)
- [ ] Data quality validation

**Key Activities:**
1. Set up PostgreSQL database
2. Write scrapers for NSE, Screener.in
3. Backfill historical data
4. Implement HMM regime detection
5. Test point-in-time correctness

**Go/No-Go Criteria:**
- [ ] 99%+ data completeness for Nifty 200
- [ ] HMM correctly identifies 2020 crash, 2017-18 bull run
- [ ] No look-ahead bias detected

---

### Phase 2: Core Strategies & Backtesting (Weeks 5-12)

**Deliverables:**
- [ ] 8 core strategies implemented (1, 3, 5, 6, 7, 9, 10, 12 from table)
- [ ] V1 entry filters (5-stage system)
- [ ] V1 portfolio optimization (mean-variance)
- [ ] Backtests (2020-2024) for each strategy
- [ ] IC monitoring setup
- [ ] Risk management (drawdown controls, position limits)
- [ ] Execution logic (market/limit orders)

**Key Activities:**
1. **Week 5-6:** Implement Strategies 1, 5, 6 (momentum, earnings, revisions)
2. **Week 7-8:** Implement Strategy 9 (GBDT core ML) - MOST CRITICAL
3. **Week 9-10:** Implement Strategies 3, 7, 10 (stat arb, factors, GBDT events)
4. **Week 11:** Entry filters + portfolio optimization
5. **Week 12:** Integration, backtesting, validation

**Go/No-Go Criteria:**
- [ ] Backtest Sharpe >1.2 (conservative bar)
- [ ] Max DD <-15%
- [ ] IC >0.05 for ML strategies
- [ ] No obvious bugs or overfitting

---

### Phase 3: Advanced Features (Weeks 13-18)

**Deliverables:**
- [ ] V2 enhancements for existing strategies
- [ ] New V2 strategies (2, 4, 8 from table)
- [ ] Ensemble regime detection (HSMM, DLM, Clustering, GARCH)
- [ ] Abstention logic
- [ ] ML-based entry filters
- [ ] RL portfolio optimization (PPO)
- [ ] Dynamic cross-asset correlations (DCC-GARCH)
- [ ] Cross-strategy correlation monitoring
- [ ] Automated alpha decay detection
- [ ] Transaction cost optimization (PuLP)

**Key Activities:**
1. **Week 13-14:** V2 strategy enhancements + new strategies
2. **Week 15:** Ensemble regime detection
3. **Week 16:** RL portfolio construction training
4. **Week 17:** ML entry filters + automation
5. **Week 18:** Integration testing, full system backtest

**Go/No-Go Criteria:**
- [ ] V2 improvements show >10% Sharpe increase vs V1
- [ ] RL portfolio doesn't underperform mean-variance by >5%
- [ ] Abstention logic reduces max DD by >2%
- [ ] Full system backtest: Sharpe >1.5, DD <-12%

---

### Phase 4: Paper Trading & Refinement (Weeks 19-26, ~2 months)

**Deliverables:**
- [ ] Live paper trading with ₹20L virtual capital
- [ ] Real-time monitoring dashboard
- [ ] Performance attribution reports
- [ ] Weekly IC tracking
- [ ] Execution slippage analysis
- [ ] Optional V2 features (RL hedging, liquidity provision)

**Key Activities:**
1. **Week 19:** Deploy paper trading system
2. **Week 20-26:** Monitor, iterate, fix issues
3. Track metrics:
   - IC weekly
   - Sharpe (rolling 30-day)
   - Slippage vs assumptions
   - Regime detection accuracy
   - Filter effectiveness

**Go/No-Go Criteria for Live Trading:**

| Metric | Green Light (Go Live) | Yellow (Extend Paper) | Red (Redesign) |
|--------|----------------------|---------------------|----------------|
| **Sharpe** | >1.5 | 1.0-1.5 | <1.0 |
| **Max DD** | <-12% | -12% to -15% | >-15% |
| **IC** | >0.05 | 0.03-0.05 | <0.03 |
| **Slippage** | <0.20% | 0.20-0.30% | >0.30% |
| **Data Uptime** | >99% | 95-99% | <95% |
| **System Stability** | No crashes | Minor issues | Major bugs |

---

### Phase 5: Live Trading (Week 27+)

**Initial Deployment:**
- Start with 50% capital (₹10L)
- Gradual ramp-up over 2 months
- Daily monitoring (first month)

**Month 1-2:**
- Monitor all metrics closely
- Expect some deviation from backtest (slippage, regime changes)
- Acceptable if Sharpe >1.0 and DD <-10%

**Month 3+:**
- Scale to 100% (₹20L) if performance meets targets
- Monthly strategy reviews
- Quarterly model retraining

**Ongoing:**
- Weekly IC monitoring → Auto-kill if needed
- Monthly regime recalibration
- Quarterly performance attribution
- Annual deep review + research for new strategies

---

## EXPECTED PERFORMANCE METRICS

### Conservative Case (60% Probability)

**Assumptions:**
- Strategies perform at lower end of expectations
- Higher transaction costs (0.20% slippage)
- Some strategies fail (2-3 out of 12)

| Metric | Value |
|--------|-------|
| **Gross Annual Return** | 34% |
| **Transaction Costs** | -6% |
| **Net Annual Return (XIRR)** | 28% |
| **Sharpe Ratio** | 1.9 |
| **Maximum Drawdown** | -14% |
| **Win Rate** | 60% |
| **Calmar Ratio** | 2.0 |

**3-Year Projection (₹20L start):**
- Year 1: ₹25.6L
- Year 2: ₹32.8L
- Year 3: ₹42.0L

---

### Base Case (30% Probability)

**Assumptions:**
- Strategies perform as expected
- Transaction costs as modeled (0.15%)
- 1-2 strategies underperform but don't fail

| Metric | Value |
|--------|-------|
| **Gross Annual Return** | 39% |
| **Transaction Costs** | -6% |
| **Net Annual Return (XIRR)** | 33% |
| **Sharpe Ratio** | 2.5 |
| **Maximum Drawdown** | -10% |
| **Win Rate** | 66% |
| **Calmar Ratio** | 3.3 |

**3-Year Projection (₹20L start):**
- Year 1: ₹26.6L
- Year 2: ₹35.4L
- Year 3: ₹47.1L

---

### Optimistic Case (10% Probability)

**Assumptions:**
- Strategies perform at upper end
- Better execution (0.10% slippage)
- All major strategies work well

| Metric | Value |
|--------|-------|
| **Gross Annual Return** | 45% |
| **Transaction Costs** | -7% |
| **Net Annual Return (XIRR)** | 38% |
| **Sharpe Ratio** | 3.0 |
| **Maximum Drawdown** | -8% |
| **Win Rate** | 70% |
| **Calmar Ratio** | 4.8 |

**3-Year Projection (₹20L start):**
- Year 1: ₹27.6L
- Year 2: ₹38.1L
- Year 3: ₹52.6L

---

## RISK FACTORS & MITIGATIONS

### Risk 1: Model Overfitting
- **Mitigation:** Walk-forward CV, purged K-fold, IC monitoring, SHAP analysis
- **Kill Switch:** If IC <0.03 for 2 months

### Risk 2: Regime Change
- **Mitigation:** Train across multiple regimes (2015-2024), quarterly retrain
- **Kill Switch:** If DD >15%

### Risk 3: Data Quality
- **Mitigation:** Daily validation, corporate action adjustments, survivorship bias correction
- **Monitoring:** Automated data quality checks

### Risk 4: Execution Slippage
- **Mitigation:** Conservative assumptions (0.15%), limit orders, liquidity filters
- **Monitoring:** Track actual vs assumed slippage weekly

### Risk 5: Alpha Decay
- **Mitigation:** 12 diversified strategies, automated IC monitoring, continuous R&D
- **Response:** Auto-kill dying strategies, develop new ones

### Risk 6: Black Swan Events
- **Mitigation:** Dynamic hedging, drawdown controls, abstention regime
- **Example:** 2020 COVID crash - abstention would trigger at -8% DD, reduce to 30% equity

### Risk 7: Technology Failures
- **Mitigation:** Robust infrastructure, automated backups, fallback to manual
- **Monitoring:** System uptime >99%

---

## SUCCESS CRITERIA SUMMARY

### System-Level (What Makes This Institutional-Grade)

✅ **Multi-Asset Allocation** (not equity-only retail thinking)  
✅ **Ensemble Regime Detection** (not single model)  
✅ **Formal Abstention Logic** (knowing when NOT to trade)  
✅ **12 Diversified Strategies** (not relying on 1-2)  
✅ **ML/RL Optimization** (adaptive, not static)  
✅ **Automated Alpha Decay Detection** (kills dying strategies)  
✅ **Cross-Strategy Correlation Monitoring** (avoids crowding)  
✅ **Budget-Conscious** (95% free data)  
✅ **Institutional Techniques** (GBDT, VRP, Stat Arb, RL - used by real funds)  
✅ **Comprehensive Risk Management** (VaR, hedging, drawdown controls)  
✅ **Proper Validation** (walk-forward, IC monitoring, overfitting detection)  

### Performance Targets

**Minimum Viable (Conservative):**
- Net XIRR: 28%+
- Sharpe: 1.9+
- Max DD: <-14%

**Target (Base Case):**
- Net XIRR: 33%
- Sharpe: 2.5
- Max DD: <-10%

**Stretch (Optimistic):**
- Net XIRR: 38%
- Sharpe: 3.0
- Max DD: <-8%

---

## APPENDIX: V1 vs V2 COMPARISON TABLE

| Component | V1 Baseline | V2 Enhancement | Impact | Phase |
|-----------|-------------|----------------|--------|-------|
| **Regime Detection** | 4-state HMM | 4-model ensemble (HSMM, DLM, Clustering, GARCH) | Better regime calls, uncertainty quantification | 1→3 |
| **Abstention Logic** | None | 7-trigger formal system | Avoid 5-10 drawdowns/year, +25% Sharpe | 2 |
| **Entry Filters** | Static thresholds | ML-based dynamic thresholds | +15% filter precision, +4% win rate | 2→3 |
| **Strategies** | 8 strategies | 12 strategies (added VRP, Liquidity, Factor Timing, enhanced others) | +5-10% gross alpha | 2→3 |
| **Portfolio Optimization** | Mean-variance (static) | PPO RL (adaptive) | 30% faster regime adaptation, +0.3 Sharpe | 2→3 |
| **Hedge Ratios** | Static rules (30-50%) | SAC RL (dynamic 0-60%) | 60% hedging cost savings, -3% max DD | 2→4 |
| **Cross-Asset Correlations** | Static assumptions | DCC-GARCH (time-varying) | +2-3% alpha from India-specific trades | 2→3 |
| **Alpha Decay Detection** | Manual monthly IC checks | Automated weekly monitoring + auto-kill | Avoid 3-6 months losses, +0.3 Sharpe | 2→3 |
| **Strategy Correlation** | None | Crowding detection + position adjustment | Avoid 20-30% crowded trades, +0.2 Sharpe | 3 |
| **Transaction Cost Optimization** | Fixed weekly rebalancing | PuLP dynamic scheduling | -1.2% annual costs | 3 |
| **Data Cost** | ₹25k-65k/year | ₹0-3.5k/year | -₹21.5k-61.5k savings | All |
| **Robustness Testing** | Simple backtest | Monte Carlo + regime-conditional + bootstrap | Higher confidence in estimates | 2→3 |
| **Expected Sharpe** | 1.8-2.4 | 2.5-3.1 | +0.5-0.9 | - |
| **Expected Max DD** | -12% to -18% | -8% to -14% | -3% to -5% | - |

---

## FINAL NOTES

**This is a Living Document:**
- Update as you build and learn
- Add new strategies as you discover them
- Refine estimates based on actual results

