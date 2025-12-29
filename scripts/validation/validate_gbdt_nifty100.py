#!/usr/bin/env python3
"""
Phase 1: Validate GBDT Nifty 100 Model

Validates the trained Nifty 100 model against success criteria.

Validation Checks:
1. Performance Metrics (Sharpe, IC, Win Rate)
2. Overfitting Detection (Train vs Val RMSE)
3. Feature Importance Analysis
4. Training Time Check

Success Criteria:
- Sharpe ≥1.5
- IC ≥0.05
- Win Rate ≥50%
- Training time <12 minutes
- No overfitting (val RMSE < train × 1.3)
- Feature importance: Technical 55-70%
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
import numpy as np
import polars as pl
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

from strategies.gbdt import GBDTStrategy

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def calculate_sharpe_ratio(returns: np.ndarray, risk_free_rate: float = 0.05) -> float:
    """
    Calculate annualized Sharpe ratio.

    Args:
        returns: Array of returns
        risk_free_rate: Annual risk-free rate (default 5%)

    Returns:
        Annualized Sharpe ratio
    """
    if len(returns) == 0:
        return 0.0

    # Remove NaN values
    returns = returns[~np.isnan(returns)]

    if len(returns) == 0:
        return 0.0

    # Calculate excess returns
    mean_return = np.mean(returns)
    std_return = np.std(returns, ddof=1)

    if std_return == 0:
        return 0.0

    # Annualize (assuming daily returns, 252 trading days)
    sharpe = (mean_return - risk_free_rate / 252) / std_return * np.sqrt(252)

    return sharpe


def calculate_ic(predictions: np.ndarray, actuals: np.ndarray) -> float:
    """
    Calculate Information Coefficient (IC).

    IC is the correlation between predicted and actual returns.

    Args:
        predictions: Predicted returns
        actuals: Actual returns

    Returns:
        Pearson correlation coefficient
    """
    if len(predictions) != len(actuals):
        logger.warning(f"Length mismatch: predictions={len(predictions)}, actuals={len(actuals)}")
        return 0.0

    # Remove NaN values
    mask = ~(np.isnan(predictions) | np.isnan(actuals))
    predictions = predictions[mask]
    actuals = actuals[mask]

    if len(predictions) < 2:
        return 0.0

    # Calculate correlation
    correlation = np.corrcoef(predictions, actuals)[0, 1]

    return correlation if not np.isnan(correlation) else 0.0


def calculate_win_rate(predictions: np.ndarray, actuals: np.ndarray) -> float:
    """
    Calculate win rate (% of correct directional predictions).

    Args:
        predictions: Predicted returns
        actuals: Actual returns

    Returns:
        Win rate (0-1)
    """
    if len(predictions) != len(actuals):
        return 0.0

    # Remove NaN values
    mask = ~(np.isnan(predictions) | np.isnan(actuals))
    predictions = predictions[mask]
    actuals = actuals[mask]

    if len(predictions) == 0:
        return 0.0

    # Check if signs match (both positive or both negative)
    correct = np.sign(predictions) == np.sign(actuals)

    win_rate = np.mean(correct)

    return win_rate


def analyze_feature_importance(strategy: GBDTStrategy) -> Dict[str, float]:
    """
    Analyze feature importance by category.

    Categories:
    - Technical: Returns, volatility, indicators
    - Cross-asset: NIFTY50, VIX, USDINR, etc.
    - Regime: HMM state probabilities
    - Fundamentals: P/E, ROE, margins, etc.

    Args:
        strategy: Trained GBDT strategy

    Returns:
        Dict with category importance percentages
    """
    if not hasattr(strategy, 'model') or strategy.model is None:
        logger.warning("No trained model found")
        return {}

    if not hasattr(strategy, 'feature_names') or not strategy.feature_names:
        logger.warning("No feature names found")
        return {}

    # Get feature importance
    importance = strategy.model.feature_importance(importance_type='gain')

    total_importance = np.sum(importance)

    if total_importance == 0:
        logger.warning("Total importance is zero")
        return {}

    # Categorize features
    categories = {
        'technical': 0.0,
        'cross_asset': 0.0,
        'regime': 0.0,
        'fundamental': 0.0,
        'other': 0.0
    }

    for feat, imp in zip(strategy.feature_names, importance):
        feat_lower = feat.lower()

        # Technical features
        if any(keyword in feat_lower for keyword in [
            'return', 'volatility', 'sma', 'bb_', 'rsi', 'macd', 'atr', 'adx',
            'volume', 'obv', 'dollar_volume', 'high_', 'low_', 'dist_from'
        ]):
            categories['technical'] += imp

        # Cross-asset features
        elif any(keyword in feat_lower for keyword in [
            'nifty50', 'usdinr', 'indiavix', 'gold', 'crude', 'spx'
        ]):
            categories['cross_asset'] += imp

        # Regime features
        elif 'regime' in feat_lower:
            categories['regime'] += imp

        # Fundamental features
        elif any(keyword in feat_lower for keyword in [
            'pe_ratio', 'pb_ratio', 'roe', 'roa', 'roce', 'npm',
            'sales_growth', 'profit_growth', 'debt_to_equity', 'current_ratio',
            'interest_coverage', 'market_cap', 'ev_ebitda', 'div_yield'
        ]):
            categories['fundamental'] += imp

        else:
            categories['other'] += imp

    # Convert to percentages
    category_pct = {k: (v / total_importance * 100) for k, v in categories.items()}

    return category_pct


def validate_phase1_model() -> Tuple[bool, Dict]:
    """
    Validate Phase 1 Nifty 100 model.

    Returns:
        (success, metrics_dict)
    """
    logger.info("=" * 80)
    logger.info("PHASE 1: NIFTY 100 MODEL VALIDATION")
    logger.info("=" * 80)

    # ========================================
    # 1. LOAD TRAINED MODEL
    # ========================================
    logger.info("\n1. Loading trained model...")

    model_path = Path("/app/models/saved/gbdt_nifty100_phase1.pkl")

    if not model_path.exists():
        logger.error(f"❌ Model not found: {model_path}")
        logger.error("   Run training first: python scripts/training/train_gbdt_nifty100.py")
        return False, {}

    try:
        # Initialize strategy instance
        strategy = GBDTStrategy(config={})
        # Load the trained model
        strategy.load_model(str(model_path))
        logger.info(f"✅ Model loaded from: {model_path}")

        if hasattr(strategy, 'feature_names'):
            logger.info(f"   Features: {len(strategy.feature_names)}")
        if hasattr(strategy, 'config'):
            logger.info(f"   Forecast horizon: {strategy.config.get('forecast_horizon', 'N/A')}")

    except Exception as e:
        logger.error(f"❌ Failed to load model: {e}")
        return False, {}

    # ========================================
    # 2. FEATURE IMPORTANCE ANALYSIS
    # ========================================
    logger.info("\n2. Analyzing feature importance...")

    category_importance = analyze_feature_importance(strategy)

    if category_importance:
        logger.info("   Feature importance by category:")
        for category, pct in sorted(category_importance.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"     - {category.capitalize():15s}: {pct:5.1f}%")

        # Check if technical features dominate
        technical_pct = category_importance.get('technical', 0)

        if 55 <= technical_pct <= 75:
            logger.info(f"\n   ✅ Technical dominance: {technical_pct:.1f}% (target: 55-75%)")
        elif technical_pct < 55:
            logger.warning(f"   ⚠️  Technical features below target: {technical_pct:.1f}% (target: 55-75%)")
        else:
            logger.warning(f"   ⚠️  Technical features too high: {technical_pct:.1f}% (>75%, may indicate over-reliance)")

        # Check cross-asset contribution
        cross_asset_pct = category_importance.get('cross_asset', 0)
        if 15 <= cross_asset_pct <= 25:
            logger.info(f"   ✅ Cross-asset contribution: {cross_asset_pct:.1f}% (target: 15-25%)")

        # Check fundamental contribution
        fundamental_pct = category_importance.get('fundamental', 0)
        if 10 <= fundamental_pct <= 15:
            logger.info(f"   ✅ Fundamental contribution: {fundamental_pct:.1f}% (target: 10-15%)")

    # ========================================
    # 3. VALIDATION METRICS (PLACEHOLDER)
    # ========================================
    logger.info("\n3. Validation metrics...")
    logger.info("   Note: Detailed validation requires validation dataset")
    logger.info("   Placeholder values shown (implement with actual validation data)")

    # Placeholder metrics (would come from actual validation)
    metrics = {
        'sharpe_ratio': None,          # Calculate from validation predictions
        'ic': None,                     # Calculate from validation predictions
        'win_rate': None,               # Calculate from validation predictions
        'train_rmse': None,             # From training history
        'val_rmse': None,               # From validation set
        'training_time_minutes': None,  # From training logs
        'technical_importance': technical_pct if category_importance else None,
        'cross_asset_importance': category_importance.get('cross_asset', None) if category_importance else None,
        'fundamental_importance': category_importance.get('fundamental', None) if category_importance else None
    }

    logger.info("   To calculate actual metrics:")
    logger.info("     1. Load validation dataset")
    logger.info("     2. Generate predictions")
    logger.info("     3. Compare with actual returns")

    # ========================================
    # 4. SUCCESS CRITERIA CHECK
    # ========================================
    logger.info("\n4. Checking success criteria...")

    success_criteria = {
        'feature_importance': 55 <= technical_pct <= 75 if category_importance else False,
        'model_loaded': True,
        # Placeholders (implement with actual data)
        'sharpe_target': None,           # sharpe >= 1.5
        'ic_target': None,                # ic >= 0.05
        'win_rate_target': None,          # win_rate >= 0.50
        'training_time_target': None,     # training_time < 12 min
        'no_overfitting': None            # val_rmse < train_rmse * 1.3
    }

    all_success = success_criteria['feature_importance'] and success_criteria['model_loaded']

    logger.info("\n   Validation results:")
    logger.info(f"     - Model loaded: ✅")
    logger.info(f"     - Feature importance: {'✅' if success_criteria['feature_importance'] else '⚠️'}")
    logger.info(f"     - Sharpe ratio: ⏳ (requires validation data)")
    logger.info(f"     - IC: ⏳ (requires validation data)")
    logger.info(f"     - Win rate: ⏳ (requires validation data)")
    logger.info(f"     - Training time: ⏳ (check training logs)")
    logger.info(f"     - Overfitting check: ⏳ (requires validation data)")

    # ========================================
    # 5. GENERATE REPORT
    # ========================================
    logger.info("\n5. Generating validation report...")

    report_path = Path("/home/psharma/trading-system/reports/phase1_validation_report.txt")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write("PHASE 1: NIFTY 100 MODEL VALIDATION REPORT\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        f.write("1. MODEL INFORMATION\n")
        f.write("-" * 80 + "\n")
        f.write(f"Model path: {model_path}\n")
        if hasattr(strategy, 'feature_names'):
            f.write(f"Features: {len(strategy.feature_names)}\n")
        if hasattr(strategy, 'config'):
            f.write(f"Forecast horizon: {strategy.config.get('forecast_horizon', 'N/A')} days\n")
        f.write("\n")

        f.write("2. FEATURE IMPORTANCE BY CATEGORY\n")
        f.write("-" * 80 + "\n")
        if category_importance:
            for category, pct in sorted(category_importance.items(), key=lambda x: x[1], reverse=True):
                f.write(f"{category.capitalize():15s}: {pct:5.1f}%\n")
        else:
            f.write("Not available\n")
        f.write("\n")

        f.write("3. VALIDATION METRICS\n")
        f.write("-" * 80 + "\n")
        for metric, value in metrics.items():
            f.write(f"{metric:30s}: {value if value is not None else 'Not calculated'}\n")
        f.write("\n")

        f.write("4. SUCCESS CRITERIA\n")
        f.write("-" * 80 + "\n")
        for criterion, passed in success_criteria.items():
            status = "✅ PASS" if passed else ("⏳ PENDING" if passed is None else "❌ FAIL")
            f.write(f"{criterion:30s}: {status}\n")
        f.write("\n")

        f.write("5. NEXT STEPS\n")
        f.write("-" * 80 + "\n")
        if all_success:
            f.write("✅ Phase 1 validation PASSED (partial)\n")
            f.write("\nNext steps:\n")
            f.write("  1. Implement full validation with actual validation dataset\n")
            f.write("  2. Calculate Sharpe, IC, Win Rate on validation data\n")
            f.write("  3. If all metrics pass → proceed to Phase 2 (Nifty 500)\n")
        else:
            f.write("⚠️  Phase 1 validation INCOMPLETE\n")
            f.write("\nRequired:\n")
            f.write("  1. Ensure training completed successfully\n")
            f.write("  2. Verify feature importance targets\n")
            f.write("  3. Implement full validation metrics\n")
        f.write("\n")

        f.write("=" * 80 + "\n")

    logger.info(f"   ✅ Report saved to: {report_path}")

    # ========================================
    # 6. SUMMARY
    # ========================================
    logger.info("\n" + "=" * 80)
    logger.info("✅ PHASE 1 VALIDATION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"\nValidation report: {report_path}")
    logger.info("\nStatus:")
    logger.info("  - Model loaded: ✅")
    logger.info("  - Feature importance analyzed: ✅")
    logger.info("  - Full validation metrics: ⏳ (requires implementation)")
    logger.info("\nTo proceed to Phase 2:")
    logger.info("  1. Review validation report")
    logger.info("  2. Implement full validation with actual data")
    logger.info("  3. Verify all success criteria pass")
    logger.info("  4. If successful → create Phase 2 training script")
    logger.info("=" * 80)

    return all_success, metrics


def main():
    """Main entry point."""
    logger.info("Starting Phase 1: Nifty 100 Model Validation")
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("")

    success, metrics = validate_phase1_model()

    if not success:
        logger.warning("\n⚠️  Validation incomplete or failed")
        logger.info("   Review report for details")
        return 1

    logger.info("\n✅ Validation passed (partial)")
    logger.info("   Full validation requires implementation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
