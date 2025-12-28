# Testing Scripts

Validation and testing scripts for the trading system.

## Overview

Testing scripts validate different components of the trading system:
- Data ingestion from NSE and Yahoo Finance
- Feature engineering pipeline
- Model training and predictions
- Strategy backtesting
- End-to-end workflow integration

## Directory Structure

```
tests/
├── integration/          # End-to-end integration tests
│   ├── test_data_ingestion.py
│   ├── test_ingestion.py
│   └── test_pipeline.py
├── features/            # Feature engineering tests
│   ├── test_features.py
│   └── test_new_features.py
├── strategies/          # Strategy backtest tests
│   ├── test_momentum_backtest.py
│   └── test_gbdt_backtest.py
└── data_sources/        # Data source validation tests
    └── test_nse_archives.py
```

## Test Categories

### Integration Tests (`integration/`)

End-to-end tests that validate complete workflows from data fetching to storage.

**Purpose**: Ensure all components work together correctly

**When to run**: After major changes, before deployments, in CI/CD

---

### Feature Tests (`features/`)

Tests for feature engineering pipeline and calculations.

**Purpose**: Validate feature generation produces correct results

**When to run**: After modifying feature engineering code, before retraining models

---

### Strategy Tests (`strategies/`)

Backtests for trading strategies on historical data.

**Purpose**: Validate strategy logic and performance metrics

**When to run**: Before deploying strategies, after model changes

---

### Data Source Tests (`data_sources/`)

Tests for external data source connectivity and reliability.

**Purpose**: Validate data fetching from NSE, Yahoo Finance, etc.

**When to run**: When data issues occur, periodically to check source reliability

---

## Integration Tests

### test_data_ingestion.py

**Purpose**: Test complete data ingestion pipeline

**What it tests**:
- NSE data fetching for multiple stocks
- Yahoo Finance fallback mechanism
- Data validation (OHLCV format)
- Database storage
- Error handling for missing data
- Success rate calculation

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_data_ingestion.py
```

**Duration**: ~5 minutes

**Expected Output**:
```
Testing NSE data fetch...
✅ NSE fetch successful
Testing Yahoo fallback...
✅ Yahoo fallback works
Testing database storage...
✅ Data stored correctly
Success rate: 95%
```

**Pass Criteria**:
- At least 80% of data fetched successfully
- Database storage working
- No critical errors

---

### test_ingestion.py

**Purpose**: Test individual data source connectivity

**What it tests**:
- NSE API endpoint availability
- Yahoo Finance API connectivity
- Response format validation
- Data schema compliance
- Error handling

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_ingestion.py
```

**Duration**: ~2 minutes

**Expected Output**:
```
Testing NSE connection...
✅ NSE API responding
Testing Yahoo Finance...
✅ Yahoo API responding
Validating response format...
✅ Schema valid
```

**When to use**:
- Debug data source issues
- Verify external API changes
- Check network connectivity

---

### test_pipeline.py

**Purpose**: End-to-end pipeline test from data to predictions

**What it tests**:
- Sample data loading
- Feature generation (all feature types)
- Model training (HMM + GBDT)
- Prediction generation
- Database persistence
- Complete workflow validation

**Usage**:
```bash
docker exec trading_worker python scripts/tests/integration/test_pipeline.py
```

**Duration**: ~10-15 minutes

**Expected Output**:
```
Loading sample data...
✅ 1000 rows loaded
Generating features...
✅ 50 features generated
Training HMM model...
✅ HMM trained (3 states)
Training GBDT model...
✅ GBDT trained (100 trees)
Generating predictions...
✅ Predictions generated for 10 stocks
All tests passed!
```

**When to use**:
- Validate entire system after major changes
- Integration testing before deployment
- Verify end-to-end data flow

---

## Feature Tests

### test_features.py

**Purpose**: Test feature engineering pipeline

**What it tests**:
- Technical features (RSI, MACD, Bollinger Bands, etc.)
- Volume features (volume MA, OBV, etc.)
- Cross-asset features (correlations, spreads)
- Fundamental features (P/E normalization, ratios)
- Sentiment features (rolling sentiment scores)
- Feature validity (no NaN, Inf, or negative values where invalid)

**Usage**:
```bash
docker exec trading_worker python scripts/tests/features/test_features.py
```

**Duration**: ~5 minutes

**Expected Output**:
```
Testing technical features...
✅ RSI calculation correct
✅ MACD calculation correct
✅ Bollinger Bands correct
Testing volume features...
✅ Volume MA correct
✅ OBV correct
Testing cross-asset features...
✅ Correlations calculated
Testing fundamentals...
✅ P/E normalization correct
Testing sentiment...
✅ Sentiment scores valid
All feature tests passed!
```

**Pass Criteria**:
- All features calculate without errors
- No NaN values in critical features
- Feature ranges are valid
- Historical calculations match expected results

**When to use**:
- After modifying feature engineering code
- Before model retraining
- To debug feature calculation issues

---

### test_new_features.py

**Purpose**: Test newly implemented features

**What it tests**:
- Latest feature additions
- New technical indicators
- Novel feature combinations
- Edge cases for new calculations

**Usage**:
```bash
docker exec trading_worker python scripts/tests/features/test_new_features.py
```

**Duration**: ~3 minutes

**When to use**:
- After adding new features to pipeline
- Validate new feature calculations
- Before merging feature additions

**Note**: This script should be updated whenever new features are added to the system.

---

## Strategy Tests

### test_momentum_backtest.py

**Purpose**: Backtest momentum trading strategy

**What it tests**:
- Momentum signal calculation
- Position sizing
- Entry/exit logic
- Returns calculation
- Performance metrics (Sharpe, max drawdown, win rate)
- Comparison to buy-and-hold benchmark

**Usage**:
```bash
docker exec trading_worker python scripts/tests/strategies/test_momentum_backtest.py
```

**Duration**: ~5 minutes

**Expected Output**:
```
Loading historical data...
✅ 180 days loaded for 10 stocks
Calculating momentum signals...
✅ Signals generated
Running backtest...
✅ Backtest complete

Performance Metrics:
  Total Return: 15.2%
  Sharpe Ratio: 1.45
  Max Drawdown: -8.3%
  Win Rate: 62%
  Benchmark (Buy & Hold): 12.1%

✅ Strategy outperforms benchmark
```

**Pass Criteria**:
- Sharpe ratio > 1.0
- Max drawdown < 15%
- Positive returns
- Outperforms buy-and-hold (optional)

**When to use**:
- Validate momentum strategy logic
- Before deploying momentum-based signals
- Compare strategy performance over time

---

### test_gbdt_backtest.py

**Purpose**: Backtest GBDT ML trading strategy

**What it tests**:
- GBDT model predictions on historical data
- Feature preparation
- Out-of-sample predictions
- Position selection (top predicted stocks)
- Returns calculation
- Performance metrics

**Usage**:
```bash
docker exec trading_worker python scripts/tests/strategies/test_gbdt_backtest.py
```

**Duration**: ~8 minutes (includes training)

**Expected Output**:
```
Loading features...
✅ 5000 rows, 50 features loaded
Training GBDT model...
✅ Model trained (validation accuracy: 68%)
Generating out-of-sample predictions...
✅ Predictions generated
Running backtest...
✅ Backtest complete

Performance Metrics:
  Total Return: 18.7%
  Sharpe Ratio: 1.62
  Max Drawdown: -6.5%
  Win Rate: 65%
  Information Ratio: 0.85

✅ Model shows predictive power
```

**Pass Criteria**:
- Validation accuracy > 60%
- Sharpe ratio > 1.0
- Positive returns
- Information ratio > 0.5

**When to use**:
- Validate GBDT model before deployment
- Test model performance on historical data
- Compare different model configurations

---

## Data Source Tests

### test_nse_archives.py

**Purpose**: Test NSE historical data archives (bhavcopy)

**What it tests**:
- NSE bhavcopy download
- Archive file format validation
- Data extraction from ZIP files
- CSV parsing
- Date format handling
- Data completeness

**Usage**:
```bash
docker exec trading_worker python scripts/tests/data_sources/test_nse_archives.py
```

**Duration**: ~3 minutes

**Expected Output**:
```
Testing NSE bhavcopy download...
✅ Archive downloaded
Testing file format...
✅ ZIP file valid
Testing data extraction...
✅ CSV extracted
Testing data parsing...
✅ Data parsed correctly (1500 stocks)
Testing date range...
✅ Historical data available
```

**When to use**:
- Validate NSE data source
- Debug NSE fetch failures
- Verify NSE website changes haven't broken scraper

---

## Running All Tests

### Quick Test Suite (Fast Validation)

```bash
# Test data sources
docker exec trading_worker python scripts/tests/integration/test_ingestion.py

# Test features
docker exec trading_worker python scripts/tests/features/test_features.py

# Estimated time: 5-10 minutes
```

### Comprehensive Test Suite

```bash
# 1. Integration tests
docker exec trading_worker python scripts/tests/integration/test_data_ingestion.py
docker exec trading_worker python scripts/tests/integration/test_ingestion.py

# 2. Feature tests
docker exec trading_worker python scripts/tests/features/test_features.py
docker exec trading_worker python scripts/tests/features/test_new_features.py

# 3. Data source tests
docker exec trading_worker python scripts/tests/data_sources/test_nse_archives.py

# 4. Strategy tests
docker exec trading_worker python scripts/tests/strategies/test_momentum_backtest.py
docker exec trading_worker python scripts/tests/strategies/test_gbdt_backtest.py

# Estimated time: 25-30 minutes
```

### Full End-to-End Test

```bash
# Complete pipeline test
docker exec trading_worker python scripts/tests/integration/test_pipeline.py

# Estimated time: 10-15 minutes
```

## CI/CD Integration

For automated testing in CI/CD pipelines:

```bash
#!/bin/bash
# ci_test.sh

set -e

echo "Running trading system tests..."

# Start services
docker-compose up -d

# Wait for services
sleep 10

# Run quick test suite
docker exec trading_worker python scripts/tests/integration/test_ingestion.py
docker exec trading_worker python scripts/tests/features/test_features.py

echo "✅ All tests passed"
```

## Test Data Requirements

### Minimal Test Data

For quick tests, seed sample data:

```bash
docker exec trading_worker python scripts/backfill/seed_sample_data.py
```

### Realistic Test Data

For comprehensive tests, use real historical data:

```bash
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

## Troubleshooting

### Issue: Tests Fail Due to Missing Data

**Solution**:
```bash
# Load sample data
docker exec trading_worker python scripts/backfill/seed_sample_data.py

# Or load real data
docker exec trading_worker python scripts/backfill/backfill_all_data.py
```

### Issue: Database Connection Errors

**Solution**:
```bash
# Check database status
docker-compose ps postgres

# Restart database
docker-compose restart postgres
```

### Issue: Feature Tests Fail

**Solution**:
1. Check if data is loaded: `SELECT COUNT(*) FROM market_data.daily_ohlcv;`
2. Verify date range has enough data (min 30 days for some features)
3. Check for NaN values in source data

### Issue: Strategy Backtest Fails

**Solution**:
1. Ensure models are trained
2. Check feature availability
3. Verify sufficient historical data (min 6 months recommended)

### Issue: NSE Data Source Test Fails

**Solution**:
1. NSE website may be down (check nseindia.com)
2. Archive format may have changed (update scraper)
3. Network connectivity issues (check docker network)

## Best Practices

1. **Run Tests After Changes**: Always run relevant tests after code modifications

2. **Test Locally Before Pushing**: Run quick test suite before committing code

3. **Use Sample Data for Development**: `seed_sample_data.py` is faster for development

4. **Full Test Before Deployment**: Run comprehensive test suite before production deployment

5. **Monitor Test Results**: Track test execution times and failure rates

6. **Update Tests With Features**: When adding features, add corresponding tests

## Test Coverage

Current test coverage:

| Component | Tests | Coverage |
|-----------|-------|----------|
| Data Ingestion | 2 | High |
| Feature Engineering | 2 | High |
| Model Training | Partial | Medium |
| Strategy Backtesting | 2 | High |
| Data Sources | 1 | Medium |

**Future Test Additions**:
- Unit tests for individual functions
- API endpoint tests
- Database migration tests
- Performance/load tests

## Writing New Tests

When adding new test scripts:

1. **Choose Correct Category**: Place in appropriate subdirectory
2. **Follow Naming Convention**: `test_<component>_<type>.py`
3. **Add Documentation**: Update this README
4. **Use Standard Format**: Follow existing test structure
5. **Log Progress**: Use logging for test output
6. **Return Exit Codes**: 0 for success, 1 for failure

**Template**:
```python
#!/usr/bin/env python3
"""
Test <component> functionality.
"""

import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_something():
    """Test specific functionality."""
    logger.info("Testing something...")
    # Test logic here
    assert result == expected, "Test failed"
    logger.info("✅ Test passed")

def main():
    try:
        test_something()
        logger.info("All tests passed!")
        return 0
    except Exception as e:
        logger.error(f"Test failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
```

## Support

For issues or questions:
1. Check test output logs for error details
2. Review this README for test-specific documentation
3. Consult main [scripts/README.md](../README.md)
4. Check database for data availability
5. Verify services are running: `docker-compose ps`
