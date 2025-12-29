# Phase 1: Nifty 100 Training - Ready to Execute

## Date: 2025-12-29

## Status: ✅ SCRIPTS CREATED - READY FOR EXECUTION

---

## What We've Built

### 1. Training Script ✅
**File**: [scripts/training/train_gbdt_nifty100.py](scripts/training/train_gbdt_nifty100.py)

**What it does**:
- Loads 100 stocks from Nifty 100 index
- Trains GBDT model on 1 year of data (2024-01-01 to 2024-12-31)
- Generates ~69 features (technical, cross-asset, regime, fundamentals)
- Uses adjusted hyperparameters for 25,200 samples
- Saves trained model to `/app/models/saved/gbdt_nifty100_phase1.pkl`

**Expected runtime**: 10-20 minutes
- Feature generation: 5-10 minutes
- Model training: 5-10 minutes

### 2. Validation Script ✅
**File**: [scripts/validation/validate_gbdt_nifty100.py](scripts/validation/validate_gbdt_nifty100.py)

**What it does**:
- Loads trained Nifty 100 model
- Analyzes feature importance by category
- Validates against success criteria
- Generates validation report

**Expected runtime**: <1 minute

---

## Phase 1 Configuration

### Training Data
```
Universe: Nifty 100 (100 stocks)
Period: 2024-01-01 to 2024-12-31 (1 year)
Expected samples: 25,200 (100 × 252 trading days)
Features: ~69 total
  - Technical: ~33 (returns, volatility, indicators)
  - Cross-asset: ~18 (NIFTY50, VIX, USDINR, etc.)
  - Regime: ~5 (HMM state probabilities)
  - Fundamentals: ~13 (P/E, ROE, margins, etc.)
```

### Hyperparameters (Adjusted for 25K Samples)
```python
{
    "num_leaves": 47,              # vs 31 baseline
    "learning_rate": 0.04,         # vs 0.05 baseline
    "min_data_in_leaf": 50,        # vs 20 baseline
    "max_depth": 7,                # same as baseline
    "lambda_l1": 0.1,
    "lambda_l2": 0.1,
    "num_boost_round": 1000,
    "early_stopping_rounds": 50
}
```

### Success Criteria
- ✅ Training time <12 minutes
- ✅ Validation Sharpe ≥1.5
- ✅ IC (Information Coefficient) ≥0.05
- ✅ Win Rate ≥50%
- ✅ No overfitting (val RMSE < train RMSE × 1.3)
- ✅ Feature importance: Technical 55-70%

---

## How to Run

### Step 1: Run Training
```bash
# Navigate to project root
cd /home/psharma/trading-system

# Run Phase 1 training
python scripts/training/train_gbdt_nifty100.py
```

**What to expect**:
1. Initializes database connection
2. Loads Nifty 100 symbols (100 stocks)
3. Generates features for 1 year (may take 5-10 min)
4. Trains GBDT model (may take 5-10 min)
5. Saves model to `/app/models/saved/gbdt_nifty100_phase1.pkl`
6. Displays summary with timing and metrics

**Watch for**:
- Feature generation progress
- Training progress (boosting rounds)
- Total training time (target: <12 min)
- Any errors or warnings

### Step 2: Run Validation
```bash
# Run Phase 1 validation
python scripts/validation/validate_gbdt_nifty100.py

# View validation report
cat reports/phase1_validation_report.txt
```

**What to expect**:
1. Loads trained model
2. Analyzes feature importance
3. Checks success criteria
4. Generates validation report

### Step 3: Review Results
```bash
# View validation report
cat reports/phase1_validation_report.txt
```

**Check**:
- Feature importance breakdown (technical should be 55-70%)
- Model characteristics
- Success criteria status

---

## Data Verification (Before Running)

**OHLCV Data** ✅:
```sql
-- Verify we have 2024 data
SELECT COUNT(*), COUNT(DISTINCT symbol), MIN(time::date), MAX(time::date)
FROM market_data.equity_ohlcv
WHERE time::date >= '2024-01-01' AND time::date <= '2024-12-31';
```

**Expected**: ~126,000 rows for 500 stocks (Nifty 100 is subset)

**Cross-Asset Data** ✅:
```sql
-- Verify cross-asset data for 2024
SELECT asset, COUNT(*), MIN(time::date), MAX(time::date)
FROM market_data.cross_asset
WHERE time::date >= '2024-01-01' AND time::date <= '2024-12-31'
GROUP BY asset;
```

**Expected**: ~250 days per asset (6 assets)

---

## What Happens After Successful Training

### If Validation Passes ✅:
1. **Review validation report**
   - Feature importance aligned with expectations
   - Model characteristics look good

2. **Proceed to Phase 2** (Nifty 500)
   - Create Phase 2 training script
   - Train on 250 liquid stocks from Nifty 500
   - Use 2 years of data (504 trading days)
   - Expected samples: 126,000

3. **Full Validation**
   - Walk-forward validation (2023 train, 2024 test)
   - Market cap cross-validation
   - Feature category ablation
   - Comprehensive validation report

### If Validation Fails ❌:
1. **Diagnose Issues**
   - Check training logs for errors
   - Review feature importance
   - Analyze data quality

2. **Adjust and Retry**
   - Adjust hyperparameters if needed
   - Check data coverage
   - Re-run training

---

## Troubleshooting

### Issue: NSE Data Fetcher Fails
**Symptom**: Cannot fetch Nifty 100 symbols
**Solution**: Script includes fallback list of known Nifty 100 symbols

### Issue: Feature Generation Slow
**Symptom**: Takes >15 minutes
**Expected**: 5-10 minutes for 100 stocks
**Action**: Monitor progress, acceptable if <20 minutes

### Issue: Training Fails
**Symptom**: Errors during GBDT training
**Check**:
1. Verify data availability (OHLCV, cross-asset)
2. Check database connection
3. Review logs for specific errors

### Issue: Model File Not Found (Validation)
**Symptom**: Validation can't find model
**Solution**: Ensure training completed successfully, check `/app/models/saved/gbdt_nifty100_phase1.pkl`

---

## Files Created

1. **Training Script**:
   - `scripts/training/train_gbdt_nifty100.py` (executable)

2. **Validation Script**:
   - `scripts/validation/validate_gbdt_nifty100.py` (executable)

3. **Output Files** (after execution):
   - `/app/models/saved/gbdt_nifty100_phase1.pkl` (trained model)
   - `reports/phase1_validation_report.txt` (validation report)

---

## Next Steps (Current)

**IMMEDIATE**:
1. ☐ Run training: `python scripts/training/train_gbdt_nifty100.py`
2. ☐ Run validation: `python scripts/validation/validate_gbdt_nifty100.py`
3. ☐ Review validation report
4. ☐ If successful → proceed to Phase 2 (Nifty 500)

**AFTER PHASE 1 SUCCESS**:
1. ☐ Create Phase 2 training script (Nifty 500, 2 years)
2. ☐ Create comprehensive validation script
3. ☐ Run Phase 2 training and validation
4. ☐ Deploy to production

---

## References

- [GBDT Scaling Plan](~/.claude/plans/drifting-tinkering-falcon.md)
- [Phase 2 Completion Summary](PHASE_2_COMPLETION_SUMMARY.md)
- [Existing Training Pattern](scripts/production/train_models.py)
- [GBDT Strategy](strategies/gbdt.py)
- [Feature Pipeline](lib/features/pipeline.py)

---

## Summary

✅ **Phase 1 scripts are ready**
✅ **All data is backfilled (OHLCV, cross-asset, fundamentals)**
✅ **Configuration validated**

**Next action**: Run the training script and let the model train!

```bash
python scripts/training/train_gbdt_nifty100.py
```

Estimated time: 10-20 minutes for full training cycle.
