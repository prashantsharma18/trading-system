# Model Validation and Inference Guide

This guide explains how model validation works in the GBDT training pipeline and how to use trained models to generate stock predictions.

---

## Table of Contents
1. [Model Validation Process](#model-validation-process)
2. [Understanding Validation Metrics](#understanding-validation-metrics)
3. [Using Trained Models for Predictions](#using-trained-models-for-predictions)
4. [Monitoring Model Performance](#monitoring-model-performance)

---

## Model Validation Process

### Overview

The GBDT model uses **time-series cross-validation** to ensure the model generalizes well to unseen data. This happens automatically during training in the `train_model()` method.

### Validation Steps

#### 1. **Data Split** (80/20 Train/Validation)

Location: [strategies/gbdt.py:308-310](../strategies/gbdt.py#L308-L310)

```python
X_train, X_val, y_train, y_val = train_test_split(
    X, y,
    test_size=0.2,        # 20% for validation
    random_state=42,      # Reproducible splits
    shuffle=False         # Preserve temporal order (critical for time-series!)
)
```

**Why `shuffle=False`?**
- Financial data has temporal dependencies
- Shuffling would leak future information into training
- We train on earlier data, validate on later data (realistic scenario)

**Example:**
- Training data: 2024-01-01 to 2024-09-30 (80%)
- Validation data: 2024-10-01 to 2024-12-27 (20%)

---

#### 2. **Training with Early Stopping**

Location: [strategies/gbdt.py:329-336](../strategies/gbdt.py#L329-L336)

```python
self.model = lgb.train(
    params,
    train_data,
    num_boost_round=1000,           # Max iterations
    valid_sets=[train_data, val_data],  # Track both train & val metrics
    valid_names=["train", "valid"],
    callbacks=[
        lgb.early_stopping(stopping_rounds=50)  # Stop if val metric doesn't improve for 50 rounds
    ]
)
```

**How Early Stopping Works:**
- Model trains iteratively (boosting rounds)
- After each round, validation RMSE is calculated
- If validation RMSE doesn't improve for 50 consecutive rounds → **STOP**
- This prevents overfitting (model memorizing training data)

**Example Output:**
```
[LightGBM] [Info] Training until validation scores don't improve for 50 rounds
[LightGBM] [Info] [50]	train's rmse:0.0421	valid's rmse:0.0438
[LightGBM] [Info] [100]	train's rmse:0.0389	valid's rmse:0.0415
[LightGBM] [Info] [150]	train's rmse:0.0367	valid's rmse:0.0402  ← Best validation score
[LightGBM] [Info] [200]	train's rmse:0.0351	valid's rmse:0.0405  ← Val getting worse
[LightGBM] [Info] Early stopping, best iteration is: [150]
```

---

#### 3. **Validation Metrics Calculation**

Location: [strategies/gbdt.py:356-373](../strategies/gbdt.py#L356-L373)

```python
# Generate predictions on both sets
train_pred = self.model.predict(X_train)
val_pred = self.model.predict(X_val)

# Calculate metrics
train_rmse = np.sqrt(np.mean((train_pred - y_train) ** 2))
val_rmse = np.sqrt(np.mean((val_pred - y_val) ** 2))      # ← KEY METRIC
train_mae = np.mean(np.abs(train_pred - y_train))
val_mae = np.mean(np.abs(val_pred - y_val))
correlation = np.corrcoef(val_pred, y_val)[0, 1]          # ← KEY METRIC
```

These metrics are:
1. Logged to **Prefect** flow logs
2. Logged to **MLflow** experiment tracking
3. Saved to **PostgreSQL** `monitoring.model_registry` table

---

## Understanding Validation Metrics

### Key Metrics

#### 1. **Validation RMSE** (Root Mean Squared Error)

**What it measures:** Average prediction error on unseen data

**Formula:** `√(mean((predictions - actuals)²))`

**Interpretation:**
- **Lower is better** (0.0 = perfect predictions)
- For return prediction: RMSE of 0.04 means ±4% average error
- Compare with baseline (e.g., predicting mean return)

**Example:**
```
Train RMSE: 0.0367  ← Model fits training data well
Val RMSE:   0.0402  ← Model generalizes reasonably (only 9.5% worse)
```

---

#### 2. **Correlation** (Spearman/Pearson)

**What it measures:** How well predictions rank stocks (even if magnitude is off)

**Range:** -1 to +1
- **+1.0** = Perfect positive correlation (predictions perfectly rank stocks)
- **0.0** = No correlation (random predictions)
- **-1.0** = Perfect negative correlation (predictions are backwards)

**Interpretation:**
- **> 0.15**: Good for stock ranking (what we need!)
- **> 0.25**: Excellent
- **< 0.10**: Model not learning useful patterns

**Example:**
```
Correlation: 0.21  ← Model can rank stocks better than random!
```

**Why it matters:**
- For long-only strategy, we only buy top-ranked stocks
- Don't need exact return predictions, just correct ranking
- Correlation of 0.20 means top-predicted stocks outperform bottom-predicted

---

#### 3. **Overfitting Ratio**

**What it measures:** How much model memorizes training data vs generalizing

**Formula:** `val_rmse / train_rmse`

**Interpretation:**
- **1.0** = Perfect generalization (validation = training performance)
- **1.1** = 10% worse on validation (acceptable)
- **1.3+** = Overfitting (model memorized training data)

**Example:**
```
Train RMSE: 0.0367
Val RMSE:   0.0402
Overfitting Ratio: 0.0402 / 0.0367 = 1.095  ← Good! Only 9.5% worse
```

**Stored in database:**
```sql
SELECT
    model_version,
    train_rmse,
    val_rmse,
    overfitting_ratio,
    correlation
FROM monitoring.model_registry
ORDER BY created_at DESC
LIMIT 5;
```

---

### Viewing Metrics

#### 1. **Prefect UI** (During Flow Execution)
1. Open http://localhost:4200
2. Go to Flow Runs → weekly-model-retrain-nifty100
3. Click on latest run → Logs
4. Search for "Validation Metrics"

```
Validation Metrics:
  Train RMSE: 0.0367
  Val RMSE: 0.0402
  Train MAE: 0.0274
  Val MAE: 0.0298
  Correlation: 0.2145
  Training time: 82.3s
```

---

#### 2. **MLflow UI** (Experiment Tracking)
1. Open http://localhost:5000
2. Go to **Experiments**
3. Click on experiment (e.g., `gbdt_nifty100_v3_full_ml`)
4. View runs sorted by validation RMSE

**Metrics tracked:**
- `train_rmse`, `val_rmse`, `train_mae`, `val_mae`
- `correlation` (prediction-actual correlation)
- `num_samples`, `num_features`
- `training_time_sec`

**Artifacts stored:**
- Feature importance chart
- Feature set manifest (JSON)
- Model binary (LightGBM)

---

#### 3. **Database** (Historical Tracking)

```sql
-- View all trained models
SELECT
    model_name,
    model_version,
    feature_version,
    val_rmse,
    correlation,
    overfitting_ratio,
    deployment_status,
    created_at
FROM monitoring.model_registry
ORDER BY created_at DESC;

-- Compare feature versions
SELECT
    feature_version,
    AVG(val_rmse) as avg_val_rmse,
    AVG(correlation) as avg_correlation,
    COUNT(*) as num_models
FROM monitoring.model_registry
WHERE universe_name = 'nifty500'
GROUP BY feature_version
ORDER BY avg_correlation DESC;
```

---

## Using Trained Models for Predictions

### Quick Start

I've created a script to load trained models and generate stock predictions:

```bash
# Use production model (default)
docker exec trading_worker python scripts/inference/get_stock_predictions.py

# Use staging model (MLflow 2.9+ uses alias "staging")
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --model-name gbdt_nifty100 \
    --stage Staging

# Use specific version number (recommended if no alias set)
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --model-name gbdt_nifty100 \
    --stage 1  # Version 1

# Get top 10 stocks
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --top-n 10

# Predict for specific date
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --date 2024-12-30
```

**Note:** MLflow 2.9+ uses **aliases** (`staging`, `production`) instead of deprecated stages (`Staging`, `Production`). The script automatically handles both APIs.

**Output:**
```
TOP 20 STOCK PREDICTIONS
================================================================================
┌────────┬──────────────────┬──────┬────────────┬──────────┬──────────┐
│ symbol │ predicted_return │ rank │ confidence │ price    │ volume   │
├────────┼──────────────────┼──────┼────────────┼──────────┼──────────┤
│ TCS    │ 0.0342           │ 1    │ 0.89       │ 4125.50  │ 2450000  │
│ INFY   │ 0.0298           │ 2    │ 0.86       │ 1847.30  │ 5320000  │
│ HDFCBK │ 0.0276           │ 3    │ 0.83       │ 1698.20  │ 8940000  │
...
└────────┴──────────────────┴──────┴────────────┴──────────┴──────────┘

💾 Predictions saved to: /app/outputs/predictions/predictions_gbdt_nifty500_20241230.csv
```

---

### Prediction Process (How It Works)

#### Step 1: Load Model from MLflow

```python
from strategies.gbdt import GBDTStrategy

# Load production model
strategy = GBDTStrategy.load_from_mlflow_registry(
    model_name="gbdt_nifty500",
    stage="Production"  # or "Staging", or version number "1", "2", etc.
)
```

This loads:
- Trained LightGBM model
- Feature names (must match training features)
- Model metadata (run_id, parameters)

---

#### Step 2: Generate Features

```python
from lib.features.pipeline import FeaturePipeline

pipeline = FeaturePipeline()

# Generate features for prediction date
features_df = pipeline.generate_all_features(
    start_date=datetime.now() - timedelta(days=365),  # Need historical data for features
    end_date=datetime.now(),
    symbols=symbols,
    include_cross_asset=True,
    include_regime=True,
    include_fundamentals=True
)
```

**Critical:** Features must match those used during training!

---

#### Step 3: Generate Predictions

```python
# Generate buy signals (internally calls model.predict())
signals = strategy.generate_signals(
    df=features_df,
    date=datetime.now()
)

# Signals are ranked by predicted return
for signal in signals[:20]:  # Top 20 stocks
    print(f"{signal.symbol}: {signal.metadata['predicted_return']:.2%} predicted return")
```

**What `generate_signals()` does:**
1. Filters stocks by liquidity (min price, min volume)
2. Prepares feature matrix matching training features
3. Calls `model.predict(X)` → predicted returns for each stock
4. Ranks stocks by predicted return (highest first)
5. Selects top N% (default: top 20%)
6. Returns `Signal` objects with BUY recommendations

---

### Manual Prediction (Advanced)

If you want direct control over predictions:

```python
import polars as pl
from strategies.gbdt import GBDTStrategy

# Load model
strategy = GBDTStrategy.load_from_mlflow_registry(
    model_name="gbdt_nifty500",
    stage="Production"
)

# Prepare features (must match training features!)
X = features_df.select(strategy.feature_names).to_numpy()

# Get raw predictions
predictions = strategy.model.predict(X)

# Add to dataframe
results = features_df.with_columns([
    pl.Series("predicted_return", predictions.tolist())
]).sort("predicted_return", descending=True)

# Top 20 stocks
top_stocks = results.select(["symbol", "predicted_return"]).head(20)
print(top_stocks)
```

---

## Monitoring Model Performance

### 1. **Out-of-Sample Validation** (Weekly)

After model is deployed, track actual vs predicted performance:

```sql
-- Create performance tracking table
CREATE TABLE IF NOT EXISTS monitoring.model_predictions (
    prediction_id SERIAL PRIMARY KEY,
    model_version INTEGER,
    prediction_date DATE,
    symbol VARCHAR(20),
    predicted_return FLOAT,
    actual_return FLOAT,  -- Filled after 5 days (forecast_horizon)
    rank_predicted INTEGER,
    rank_actual INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Calculate prediction accuracy
SELECT
    model_version,
    CORR(predicted_return, actual_return) as prediction_correlation,
    AVG(ABS(predicted_return - actual_return)) as mae,
    SQRT(AVG(POWER(predicted_return - actual_return, 2))) as rmse
FROM monitoring.model_predictions
WHERE actual_return IS NOT NULL
GROUP BY model_version
ORDER BY model_version DESC;
```

---

### 2. **Model Drift Detection**

Track if model performance degrades over time:

```sql
-- Weekly model performance
SELECT
    DATE_TRUNC('week', prediction_date) as week,
    AVG(correlation) as avg_correlation,
    AVG(rmse) as avg_rmse
FROM (
    SELECT
        prediction_date,
        CORR(predicted_return, actual_return) OVER (
            PARTITION BY prediction_date
        ) as correlation,
        SQRT(AVG(POWER(predicted_return - actual_return, 2))) OVER (
            PARTITION BY prediction_date
        ) as rmse
    FROM monitoring.model_predictions
    WHERE actual_return IS NOT NULL
) subquery
GROUP BY DATE_TRUNC('week', prediction_date)
ORDER BY week DESC;
```

**Alert if:**
- Correlation drops below 0.10 (model not working)
- RMSE increases >50% from training validation (drift)

---

### 3. **Feature Importance Monitoring**

Check if features remain relevant:

```python
# Load model
strategy = GBDTStrategy.load_from_mlflow_registry("gbdt_nifty500", "Production")

# Get feature importance
importance = strategy.feature_importance

# Top 10 features
sorted_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)
for i, (feature, score) in enumerate(sorted_features[:10], 1):
    print(f"{i}. {feature}: {score:.2f}")
```

**Compare across model versions** to see if important features shift (may indicate regime change).

---

## Best Practices

### Training
1. ✅ Always use `shuffle=False` for time-series data
2. ✅ Use at least 20% validation split
3. ✅ Enable early stopping (prevents overfitting)
4. ✅ Track overfitting ratio (should be < 1.2)
5. ✅ Retrain monthly (market dynamics change)

### Validation
1. ✅ Focus on **correlation** for ranking strategies
2. ✅ RMSE is secondary (exact magnitude less important)
3. ✅ Check feature importance (are features sensible?)
4. ✅ Compare against baseline (e.g., predict mean return)

### Deployment
1. ✅ Test on Staging before Production
2. ✅ Monitor out-of-sample performance weekly
3. ✅ Keep old models (easy to rollback if new model fails)
4. ✅ Set performance thresholds for auto-alerts

### Prediction
1. ✅ Always filter by liquidity (avoid illiquid stocks)
2. ✅ Use latest data (stale features = bad predictions)
3. ✅ Diversify (top 20 stocks, not just top 1)
4. ✅ Combine with risk management (position sizing, stop-loss)

---

## FAQ

### Q: What's a good validation RMSE?

**A:** Depends on context:
- **Return prediction (5-day horizon):** RMSE < 0.05 (5%) is good
- **Compare to baseline:** If mean return is 0.01 (1%), predicting mean gives RMSE ~0.03
- **Your model:** RMSE = 0.04 is **good** (better than baseline)

### Q: What's a good correlation?

**A:** For stock ranking:
- **0.05-0.10:** Marginal (barely better than random)
- **0.10-0.20:** Good (can generate alpha)
- **0.20-0.30:** Excellent (strong predictive power)
- **0.30+:** Outstanding (rare in equity markets)

**Your model:** Correlation = 0.21 is **excellent** for a ranking strategy!

### Q: How often should I retrain?

**A:** Recommended schedule:
- **Weekly:** For experimental/research models
- **Monthly:** For production models (current setup)
- **Quarterly:** If market is stable

**Trigger retraining if:**
- Out-of-sample correlation drops below 0.10
- New data becomes available (e.g., earnings, macro events)
- Market regime changes (detected by HMM)

### Q: How do I know if my model is overfitting?

**A:** Check overfitting ratio:
```
overfitting_ratio = val_rmse / train_rmse

< 1.1  : Excellent generalization
1.1-1.2: Good (slight overfitting, acceptable)
1.2-1.5: Moderate overfitting (tune hyperparameters)
> 1.5  : Severe overfitting (reduce model complexity)
```

**Solutions:**
- Increase `lambda_l1`, `lambda_l2` (regularization)
- Reduce `num_leaves`, `max_depth` (model complexity)
- Increase `min_data_in_leaf` (require more data per leaf)
- Use more training data

### Q: Can I use the model for different universes?

**A:** **No!** Models are trained on specific universes:
- `gbdt_nifty500` → Only for Nifty 500 stocks
- `gbdt_nifty100` → Only for Nifty 100 stocks

**Why?** Feature distributions differ (large caps vs mid caps). Use the correct model for your universe.

### Q: Where are predictions saved?

**A:**
1. **Console output:** Printed during script execution
2. **CSV file:** `/app/outputs/predictions/predictions_{model}_{date}.csv`
3. **Optionally:** Save to database for tracking

---

## Summary

### Validation Process
1. **80/20 train/val split** (temporal order preserved)
2. **Early stopping** during training (prevents overfitting)
3. **Metrics calculated:** RMSE, MAE, Correlation
4. **Logged to:** Prefect, MLflow, PostgreSQL

### Key Metrics
- **Val RMSE:** 0.04 is good for 5-day return prediction
- **Correlation:** 0.21 is excellent for stock ranking
- **Overfitting Ratio:** 1.095 is ideal (only 9.5% worse on validation)

### Using Model
1. Load from MLflow: `GBDTStrategy.load_from_mlflow_registry()`
2. Generate features: `FeaturePipeline.generate_all_features()`
3. Get predictions: `strategy.generate_signals()`
4. Top stocks ranked by predicted return

### Script Location
- **Prediction script:** [scripts/inference/get_stock_predictions.py](../scripts/inference/get_stock_predictions.py)
- **Training logic:** [strategies/gbdt.py](../strategies/gbdt.py)
- **Feature pipeline:** [lib/features/pipeline.py](../lib/features/pipeline.py)

---

**Next Steps:**
1. Run prediction script to see top stocks
2. Compare predictions with actual returns after 5 days
3. Track model performance in monitoring.model_predictions table
4. Set up automated retraining (already configured in Prefect!)
