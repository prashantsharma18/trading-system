# Quick Reference: Model Predictions

## Generate Stock Predictions (Production Model)

```bash
# Default: Use production model for Nifty 500
docker exec trading_worker python scripts/inference/get_stock_predictions.py

# Use Nifty 100 model
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --model-name gbdt_nifty100

# Use staging model (for testing before promoting)
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --stage Staging

# Use specific version number
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --stage 1  # Load version 1

# Get top 10 stocks only
docker exec trading_worker python scripts/inference/get_stock_predictions.py \
    --top-n 10
```

**Output location:** `/app/outputs/predictions/predictions_{model}_{date}.csv`

---

## Check Validation Metrics

### 1. In MLflow UI
```
http://localhost:5000
→ Experiments
→ gbdt_nifty500_v3_full_ml (or your experiment)
→ Sort by val_rmse (ascending = better)
```

### 2. In Database
```sql
-- View latest models
SELECT
    model_name,
    model_version,
    val_rmse,
    correlation,
    overfitting_ratio,
    deployment_status,
    created_at
FROM monitoring.model_registry
ORDER BY created_at DESC
LIMIT 5;
```

### 3. In Prefect Logs
```
http://localhost:4200
→ Flow Runs
→ weekly-model-retrain-nifty100
→ Latest run → Logs
→ Search: "Validation Metrics"
```

---

## What Metrics Mean

| Metric | Good Value | Your Model | Interpretation |
|--------|------------|------------|----------------|
| **Val RMSE** | < 0.05 | 0.0402 | ✅ Good (4% avg error) |
| **Correlation** | > 0.15 | 0.21 | ✅ Excellent ranking ability |
| **Overfitting Ratio** | < 1.2 | 1.095 | ✅ Great generalization |

---

## Python API Usage

### Load Model and Predict

```python
from strategies.gbdt import GBDTStrategy
from lib.features.pipeline import FeaturePipeline
from datetime import datetime, timedelta

# Load production model
strategy = GBDTStrategy.load_from_mlflow_registry(
    model_name="gbdt_nifty500",
    stage="Production"
)

# Generate features
pipeline = FeaturePipeline()
features_df = pipeline.generate_all_features(
    start_date=datetime.now() - timedelta(days=365),
    end_date=datetime.now(),
    symbols=symbols,
    include_cross_asset=True,
    include_regime=True,
    include_fundamentals=True
)

# Get predictions
signals = strategy.generate_signals(df=features_df, date=datetime.now())

# Top 20 stocks
for i, signal in enumerate(signals[:20], 1):
    print(f"{i}. {signal.symbol}: {signal.metadata['predicted_return']:.2%}")
```

---

## Common Tasks

### Compare Model Versions
```sql
SELECT
    model_version,
    val_rmse,
    correlation,
    deployment_status,
    created_at
FROM monitoring.model_registry
WHERE model_name = 'gbdt_nifty500'
ORDER BY model_version DESC;
```

### Promote Model to Production
```python
from lib.mlflow_integration import MLflowTracker

tracker = MLflowTracker()
tracker.promote_to_production(
    model_name="gbdt_nifty500",
    version=3,  # Version to promote
    archive_existing=True  # Archive current production model
)
```

### Check Feature Importance
```python
strategy = GBDTStrategy.load_from_mlflow_registry("gbdt_nifty500", "Production")

# Top 10 features
importance = sorted(
    strategy.feature_importance.items(),
    key=lambda x: x[1],
    reverse=True
)
for i, (feature, score) in enumerate(importance[:10], 1):
    print(f"{i}. {feature}: {score:.2f}")
```

---

## Files and Locations

| File | Purpose |
|------|---------|
| [scripts/inference/get_stock_predictions.py](../scripts/inference/get_stock_predictions.py) | Generate predictions script |
| [docs/MODEL_VALIDATION_AND_INFERENCE.md](MODEL_VALIDATION_AND_INFERENCE.md) | Full guide (validation + inference) |
| [strategies/gbdt.py](../strategies/gbdt.py) | Model training and prediction logic |
| [lib/features/pipeline.py](../lib/features/pipeline.py) | Feature generation |

---

## Troubleshooting

### "Model not found in MLflow"
1. Check model exists: http://localhost:5000 → Models
2. Verify model name matches exactly (`gbdt_nifty500`, not `gbdt-nifty500`)
3. Check stage exists (Production/Staging)

### "Missing features"
- Model was trained on specific features
- Must generate same features for prediction
- Check `strategy.feature_names` to see required features

### "No signals generated"
- Check liquidity filters (min_price, min_volume)
- Verify features have data for prediction date
- Check logs for specific errors

---

## Next Steps

1. ✅ Run prediction script: `docker exec trading_worker python scripts/inference/get_stock_predictions.py`
2. 📊 Check output: `/app/outputs/predictions/predictions_*.csv`
3. 📈 Compare with actual returns after 5 days
4. 🔄 Set up automated retraining (already configured!)
5. 📉 Monitor performance in `monitoring.model_registry` table
