#!/usr/bin/env python3
"""
Test momentum strategy with backtesting.

This script:
1. Loads sample data
2. Generates features
3. Runs momentum strategy backtest
4. Displays performance metrics
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.features.pipeline import FeaturePipeline
from strategies.momentum import MomentumStrategy
from lib.backtest.engine import BacktestEngine, BacktestConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Run momentum strategy backtest."""

    logger.info("=" * 80)
    logger.info("MOMENTUM STRATEGY BACKTEST")
    logger.info("=" * 80)

    # Define backtest period (2 years of sample data)
    end_date = datetime(2024, 12, 31)
    start_date = datetime(2023, 1, 1)

    logger.info(f"Backtest period: {start_date.date()} to {end_date.date()}")

    # Step 1: Generate features
    logger.info("\nStep 1: Generating features...")
    pipeline = FeaturePipeline()

    # Use a subset of stocks for faster testing
    test_symbols = [
        'RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK',
        'HINDUNILVR', 'ITC', 'SBIN', 'BHARTIARTL', 'KOTAKBANK'
    ]

    features_df = pipeline.generate_all_features(
        start_date=start_date,
        end_date=end_date,
        symbols=test_symbols,
        include_cross_asset=False,  # Skip for speed
        include_regime=False  # Skip for speed
    )

    if features_df.is_empty():
        logger.error("No features generated, exiting")
        return

    logger.info(f"Features generated: {len(features_df)} rows, {len(features_df.columns)} columns")

    # Step 2: Initialize strategy
    logger.info("\nStep 2: Initializing momentum strategy...")

    strategy_config = {
        "lookback_period": 126,  # 6 months
        "top_pct": 0.30,  # Top 30% (since we have only 10 stocks)
        "max_positions": 5,  # Limit to 5 positions
        "min_price": 10.0,  # Lower threshold for testing
        "min_volume": 100_000.0,  # Lower threshold for testing
        "rebalance_days": 21  # Monthly rebalance
    }

    strategy = MomentumStrategy(config=strategy_config)
    logger.info(f"Strategy: {strategy.name}")
    logger.info(f"Config: {strategy_config}")

    # Step 3: Initialize backtest engine
    logger.info("\nStep 3: Initializing backtest engine...")

    backtest_config = BacktestConfig(
        initial_capital=2_000_000.0,  # ₹20L
        commission_pct=0.001,  # 0.1%
        slippage_pct=0.0005,  # 0.05%
        max_positions=5,
        position_size_method="equal"
    )

    engine = BacktestEngine(strategy=strategy, config=backtest_config)
    logger.info(f"Initial capital: ₹{backtest_config.initial_capital:,.0f}")

    # Step 4: Run backtest
    logger.info("\nStep 4: Running backtest...")

    results = engine.run(
        features_df=features_df,
        start_date=start_date,
        end_date=end_date
    )

    # Step 5: Display results
    logger.info("\nStep 5: Displaying results...")

    engine.print_results(results)

    # Additional analysis
    print("\n" + "=" * 80)
    print("EXPECTED vs ACTUAL PERFORMANCE")
    print("=" * 80)
    print("\nExpected (from strategy docstring):")
    print("  Sharpe Ratio:   1.2 - 1.5")
    print("  Max Drawdown:   -15%")
    print("  Win Rate:       45% - 50%")

    print("\nActual:")
    metrics = results["metrics"]
    print(f"  Sharpe Ratio:   {metrics.get('sharpe_ratio', 0):.2f}")
    print(f"  Max Drawdown:   {metrics.get('max_drawdown', 0):.2%}")
    print(f"  Win Rate:       {metrics.get('win_rate', 0):.2%}")

    # Check if meets expectations
    print("\nValidation:")
    sharpe_ok = metrics.get('sharpe_ratio', 0) >= 1.0
    dd_ok = metrics.get('max_drawdown', 0) >= -0.20  # Within 20%
    win_rate_ok = metrics.get('win_rate', 0) >= 0.40  # At least 40%

    print(f"  Sharpe >= 1.0:     {'✅ PASS' if sharpe_ok else '❌ FAIL'}")
    print(f"  Max DD >= -20%:    {'✅ PASS' if dd_ok else '❌ FAIL'}")
    print(f"  Win Rate >= 40%:   {'✅ PASS' if win_rate_ok else '❌ FAIL'}")

    if sharpe_ok and dd_ok and win_rate_ok:
        print("\n✅ Strategy meets performance expectations!")
    else:
        print("\n⚠️  Strategy performance below expectations (may need tuning)")

    print("=" * 80)

    # Save equity curve for plotting (optional)
    equity_df = results["equity_curve"]
    output_path = "/tmp/momentum_equity_curve.csv"
    equity_df.write_csv(output_path)
    logger.info(f"\nEquity curve saved to: {output_path}")

    logger.info("\n✅ Backtest complete!")


if __name__ == "__main__":
    main()
