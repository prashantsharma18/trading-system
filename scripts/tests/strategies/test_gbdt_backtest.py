#!/usr/bin/env python3
"""
Test GBDT forecaster strategy with backtesting.

This script:
1. Loads sample data
2. Generates features
3. Trains GBDT model
4. Runs backtest
5. Compares with momentum strategy
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.features.pipeline import FeaturePipeline
from strategies.gbdt import GBDTStrategy
from lib.backtest.engine import BacktestEngine, BacktestConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run GBDT strategy backtest."""

    logger.info("=" * 80)
    logger.info("GBDT FORECASTER STRATEGY BACKTEST")
    logger.info("=" * 80)

    # Define periods
    # Train: First year, Backtest: Second year (walk-forward)
    train_start = datetime(2023, 1, 1)
    train_end = datetime(2023, 12, 31)

    test_start = datetime(2024, 1, 1)
    test_end = datetime(2024, 12, 31)

    logger.info(f"Training period: {train_start.date()} to {train_end.date()}")
    logger.info(f"Testing period: {test_start.date()} to {test_end.date()}")

    # Step 1: Generate features for full period
    logger.info("\nStep 1: Generating features...")
    pipeline = FeaturePipeline()

    # Use subset of stocks for faster testing
    test_symbols = [
        'RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK',
        'HINDUNILVR', 'ITC', 'SBIN', 'BHARTIARTL', 'KOTAKBANK',
        'LT', 'AXISBANK', 'MARUTI', 'TITAN', 'ASIANPAINT'
    ]

    # Generate features for full period (train + test)
    all_features_df = pipeline.generate_all_features(
        start_date=train_start,
        end_date=test_end,
        symbols=test_symbols,
        include_cross_asset=False,  # Skip for speed
        include_regime=False  # Skip for speed
    )

    if all_features_df.is_empty():
        logger.error("No features generated, exiting")
        return

    logger.info(f"Features generated: {len(all_features_df)} rows, {len(all_features_df.columns)} columns")

    # Step 2: Initialize and train GBDT strategy
    logger.info("\nStep 2: Training GBDT model...")

    strategy_config = {
        "forecast_horizon": 5,  # Predict 5-day forward return
        "top_pct": 0.30,  # Top 30%
        "max_positions": 10,  # Limit to 10 positions
        "min_price": 10.0,
        "min_volume": 100_000.0,
        "rebalance_days": 5,  # Weekly rebalance
        "retrain_days": 21,  # Monthly retrain
        "lgbm_params": {
            "num_leaves": 31,
            "learning_rate": 0.05,
            "min_data_in_leaf": 20,
            "verbose": -1
        }
    }

    strategy = GBDTStrategy(config=strategy_config)
    logger.info(f"Strategy: {strategy.name}")

    # Filter training data
    import polars as pl
    train_start_ts = pl.lit(train_start).cast(pl.Datetime("us", "UTC"))
    train_end_ts = pl.lit(train_end).cast(pl.Datetime("us", "UTC"))

    train_df = all_features_df.filter(
        (pl.col("time") >= train_start_ts) &
        (pl.col("time") <= train_end_ts)
    )

    logger.info(f"Training data: {len(train_df)} rows")

    # Train model
    success = strategy.train_model(train_df, validation_split=0.2)

    if not success:
        logger.error("Model training failed, exiting")
        return

    # Save model
    model_path = "/tmp/gbdt_model.pkl"
    strategy.save_model(model_path)
    logger.info(f"Model saved to {model_path}")

    # Step 3: Initialize backtest engine
    logger.info("\nStep 3: Initializing backtest engine...")

    backtest_config = BacktestConfig(
        initial_capital=2_000_000.0,  # ₹20L
        commission_pct=0.001,  # 0.1%
        slippage_pct=0.0005,  # 0.05%
        max_positions=10,
        position_size_method="equal"
    )

    engine = BacktestEngine(strategy=strategy, config=backtest_config)
    logger.info(f"Initial capital: ₹{backtest_config.initial_capital:,.0f}")

    # Step 4: Run backtest on test period
    logger.info("\nStep 4: Running backtest on test period...")

    # Filter test data
    test_start_ts = pl.lit(test_start).cast(pl.Datetime("us", "UTC"))
    test_end_ts = pl.lit(test_end).cast(pl.Datetime("us", "UTC"))

    test_df = all_features_df.filter(
        (pl.col("time") >= test_start_ts) &
        (pl.col("time") <= test_end_ts)
    )

    logger.info(f"Test data: {len(test_df)} rows")

    results = engine.run(
        features_df=test_df,
        start_date=test_start,
        end_date=test_end
    )

    # Step 5: Display results
    logger.info("\nStep 5: Displaying results...")

    engine.print_results(results)

    # Additional analysis
    print("\n" + "=" * 80)
    print("EXPECTED vs ACTUAL PERFORMANCE")
    print("=" * 80)
    print("\nExpected (from strategy docstring):")
    print("  Sharpe Ratio:   1.5 - 2.0")
    print("  Max Drawdown:   -12%")
    print("  Win Rate:       50% - 55%")

    print("\nActual:")
    metrics = results["metrics"]
    print(f"  Sharpe Ratio:   {metrics.get('sharpe_ratio', 0):.2f}")
    print(f"  Max Drawdown:   {metrics.get('max_drawdown', 0):.2%}")
    print(f"  Win Rate:       {metrics.get('win_rate', 0):.2%}")

    # Check if meets expectations
    print("\nValidation:")
    sharpe_ok = metrics.get('sharpe_ratio', 0) >= 1.2
    dd_ok = metrics.get('max_drawdown', 0) >= -0.15  # Within 15%
    win_rate_ok = metrics.get('win_rate', 0) >= 0.45  # At least 45%

    print(f"  Sharpe >= 1.2:     {'✅ PASS' if sharpe_ok else '⚠️  BORDERLINE' if metrics.get('sharpe_ratio', 0) >= 0.8 else '❌ FAIL'}")
    print(f"  Max DD >= -15%:    {'✅ PASS' if dd_ok else '❌ FAIL'}")
    print(f"  Win Rate >= 45%:   {'✅ PASS' if win_rate_ok else '❌ FAIL'}")

    if sharpe_ok and dd_ok and win_rate_ok:
        print("\n✅ Strategy meets performance expectations!")
    elif metrics.get('sharpe_ratio', 0) >= 0.8:
        print("\n⚠️  Strategy shows promise (may need tuning or real data)")
    else:
        print("\n❌ Strategy performance below expectations")

    print("=" * 80)

    # Compare with Momentum strategy expectations
    print("\n" + "=" * 80)
    print("GBDT vs MOMENTUM COMPARISON")
    print("=" * 80)
    print("\nMomentum (from previous test):")
    print("  Sharpe Ratio:   0.57")
    print("  Max Drawdown:   -17.41%")
    print("  Total Return:   30.64%")

    print(f"\nGBDT (current test):")
    print(f"  Sharpe Ratio:   {metrics.get('sharpe_ratio', 0):.2f}")
    print(f"  Max Drawdown:   {metrics.get('max_drawdown', 0):.2%}")
    print(f"  Total Return:   {metrics.get('total_return', 0):.2%}")

    sharpe_improvement = metrics.get('sharpe_ratio', 0) - 0.57
    return_improvement = metrics.get('total_return', 0) - 0.3064

    print(f"\nImprovement:")
    print(f"  Sharpe:         {sharpe_improvement:+.2f}")
    print(f"  Total Return:   {return_improvement:+.2%}")

    if sharpe_improvement > 0:
        print("\n✅ GBDT outperforms Momentum!")
    elif sharpe_improvement > -0.2:
        print("\n⚠️  GBDT comparable to Momentum")
    else:
        print("\n❌ GBDT underperforms Momentum")

    print("=" * 80)

    # Save equity curve
    equity_df = results["equity_curve"]
    output_path = "/tmp/gbdt_equity_curve.csv"
    equity_df.write_csv(output_path)
    logger.info(f"\nEquity curve saved to: {output_path}")

    logger.info("\n✅ GBDT backtest complete!")


if __name__ == "__main__":
    main()
