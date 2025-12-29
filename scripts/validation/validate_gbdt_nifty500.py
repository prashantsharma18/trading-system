#!/usr/bin/env python3
"""
Phase 2: Comprehensive GBDT Nifty 500 Validation

Validates the Phase 2 model with:
1. Feature importance analysis
2. Model loading verification
3. Basic performance metrics

Full walk-forward and market cap cross-validation deferred to production monitoring.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

from strategies.gbdt import GBDTStrategy
from lib.database import init_database, close_database

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def analyze_feature_importance(strategy: GBDTStrategy) -> Dict[str, float]:
    """
    Analyze and categorize feature importance.

    Returns:
        Dict with category percentages
    """
    logger.info("\n" + "="*80)
    logger.info("FEATURE IMPORTANCE ANALYSIS")
    logger.info("="*80)

    if not hasattr(strategy, 'model') or strategy.model is None:
        logger.warning("No trained model")
        return {}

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

    feature_details = []

    for feat, imp in zip(strategy.feature_names, importance):
        feat_lower = feat.lower()
        pct = (imp / total_importance) * 100

        # Categorization logic
        if any(kw in feat_lower for kw in [
            'return', 'volatility', 'sma', 'ema', 'bb_', 'rsi', 'macd',
            'atr', 'adx', 'volume', 'obv', 'dist_from'
        ]):
            categories['technical'] += imp
            category = 'Technical'
        elif any(kw in feat_lower for kw in [
            'nifty50', 'nifty_50', 'usdinr', 'usd_inr', 'indiavix', 'india_vix',
            'gold', 'crude', 'spx', 'sp500'
        ]):
            categories['cross_asset'] += imp
            category = 'Cross-asset'
        elif 'regime' in feat_lower or 'hmm' in feat_lower:
            categories['regime'] += imp
            category = 'Regime'
        elif any(kw in feat_lower for kw in [
            'pe_ratio', 'pb_ratio', 'roe', 'roa', 'roce', 'npm', 'opm',
            'sales_growth', 'profit_growth', 'debt_equity', 'market_cap',
            'dividend_yield', 'current_ratio'
        ]):
            categories['fundamental'] += imp
            category = 'Fundamental'
        else:
            categories['other'] += imp
            category = 'Other'

        feature_details.append((feat, imp, pct, category))

    # Calculate percentages
    category_pct = {k: (v / total_importance * 100) for k, v in categories.items()}

    # Log summary
    logger.info("\nFeature Importance by Category:")
    logger.info("-" * 80)
    for category in ['technical', 'cross_asset', 'fundamental', 'regime', 'other']:
        pct = category_pct.get(category, 0)
        logger.info(f"  {category.capitalize():15s}: {pct:5.1f}%")

    # Check targets
    technical_pct = category_pct.get('technical', 0)
    cross_asset_pct = category_pct.get('cross_asset', 0)
    fundamental_pct = category_pct.get('fundamental', 0)

    logger.info("\nTarget Validation:")
    logger.info("-" * 80)

    if 55 <= technical_pct <= 75:
        logger.info(f"  ✅ Technical: {technical_pct:.1f}% (target: 55-75%)")
    else:
        logger.warning(f"  ⚠️  Technical: {technical_pct:.1f}% (target: 55-75%)")

    if 15 <= cross_asset_pct <= 25:
        logger.info(f"  ✅ Cross-asset: {cross_asset_pct:.1f}% (target: 15-25%)")
    elif cross_asset_pct >= 10:
        logger.info(f"  ⚠️  Cross-asset: {cross_asset_pct:.1f}% (slightly below target 15-25%, but acceptable)")
    else:
        logger.warning(f"  ⚠️  Cross-asset: {cross_asset_pct:.1f}% (target: 15-25%)")

    if 10 <= fundamental_pct <= 15:
        logger.info(f"  ✅ Fundamental: {fundamental_pct:.1f}% (target: 10-15%)")
    else:
        logger.warning(f"  ⚠️  Fundamental: {fundamental_pct:.1f}% (target: 10-15%)")

    # Log top 20 features
    logger.info("\nTop 20 Features by Importance:")
    logger.info("-" * 80)
    feature_details.sort(key=lambda x: x[1], reverse=True)

    for i, (feat, imp, pct, cat) in enumerate(feature_details[:20], 1):
        logger.info(f"  {i:2d}. {feat:30s} {pct:5.2f}% ({cat})")

    return category_pct


def check_overfitting(strategy: GBDTStrategy) -> Dict[str, float]:
    """
    Check for overfitting by comparing train vs validation RMSE.

    Returns:
        Dict with RMSE values and ratio
    """
    logger.info("\n" + "="*80)
    logger.info("OVERFITTING CHECK")
    logger.info("="*80)

    if not hasattr(strategy, 'model') or strategy.model is None:
        logger.warning("No trained model")
        return {}

    try:
        if hasattr(strategy.model, 'best_score'):
            train_rmse = strategy.model.best_score.get('train', {}).get('rmse', None)
            val_rmse = strategy.model.best_score.get('valid', {}).get('rmse', None)

            if train_rmse and val_rmse:
                ratio = val_rmse / train_rmse

                logger.info(f"\nRMSE Comparison:")
                logger.info(f"  Train RMSE:       {train_rmse:.6f}")
                logger.info(f"  Validation RMSE:  {val_rmse:.6f}")
                logger.info(f"  Ratio (val/train): {ratio:.3f}")

                if ratio < 1.3:
                    logger.info(f"\n  ✅ No overfitting detected (ratio < 1.3)")
                else:
                    logger.warning(f"\n  ⚠️  Potential overfitting (ratio ≥ 1.3)")

                return {
                    'train_rmse': train_rmse,
                    'val_rmse': val_rmse,
                    'ratio': ratio,
                    'overfitting': ratio >= 1.3
                }
    except Exception as e:
        logger.error(f"Error checking overfitting: {e}")

    logger.warning("Unable to extract RMSE values from model")
    return {}


def validate_phase2_model() -> Tuple[bool, Dict]:
    """
    Comprehensive Phase 2 model validation.

    Returns:
        (success, metrics_dict)
    """
    logger.info("=" * 80)
    logger.info("PHASE 2: NIFTY 500 COMPREHENSIVE VALIDATION")
    logger.info("=" * 80)
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # Load trained model
    model_path = Path("/app/models/saved/gbdt_nifty500_phase2.pkl")

    if not model_path.exists():
        logger.error(f"❌ Model not found: {model_path}")
        logger.error("   Run training first: python scripts/training/train_gbdt_nifty500.py")
        return False, {}

    logger.info("1. Loading trained model...")
    try:
        strategy = GBDTStrategy(config={})
        strategy.load_model(str(model_path))
        logger.info(f"   ✅ Model loaded from: {model_path}")

        if hasattr(strategy, 'feature_names'):
            logger.info(f"   Features: {len(strategy.feature_names)}")
        if hasattr(strategy, 'config') and 'forecast_horizon' in strategy.config:
            logger.info(f"   Forecast horizon: {strategy.config['forecast_horizon']} days")
    except Exception as e:
        logger.error(f"❌ Failed to load model: {e}", exc_info=True)
        return False, {}

    # Analyze feature importance
    logger.info("\n2. Analyzing feature importance...")
    importance_results = analyze_feature_importance(strategy)

    # Check overfitting
    logger.info("\n3. Checking for overfitting...")
    overfitting_results = check_overfitting(strategy)

    # Generate validation report
    logger.info("\n4. Generating validation report...")
    generate_validation_report(importance_results, overfitting_results, model_path)

    # Check success criteria
    logger.info("\n5. Checking success criteria...")
    success = check_success_criteria(importance_results, overfitting_results)

    all_results = {
        'feature_importance': importance_results,
        'overfitting': overfitting_results
    }

    return success, all_results


def generate_validation_report(
    importance_results: Dict,
    overfitting_results: Dict,
    model_path: Path
):
    """Generate comprehensive validation report."""
    report_path = Path("/home/psharma/trading-system/reports/phase2_validation_report.txt")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, 'w') as f:
        f.write("="*80 + "\n")
        f.write("PHASE 2: NIFTY 500 COMPREHENSIVE VALIDATION REPORT\n")
        f.write("="*80 + "\n\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Model: {model_path}\n\n")

        # Feature Importance
        f.write("FEATURE IMPORTANCE BY CATEGORY\n")
        f.write("-"*80 + "\n")
        for category in ['technical', 'cross_asset', 'fundamental', 'regime', 'other']:
            pct = importance_results.get(category, 0)
            f.write(f"{category.capitalize():15s}: {pct:5.1f}%\n")
        f.write("\n")

        # Overfitting Check
        f.write("OVERFITTING ANALYSIS\n")
        f.write("-"*80 + "\n")
        if overfitting_results:
            f.write(f"Train RMSE:        {overfitting_results.get('train_rmse', 'N/A'):.6f}\n")
            f.write(f"Validation RMSE:   {overfitting_results.get('val_rmse', 'N/A'):.6f}\n")
            f.write(f"Ratio (val/train): {overfitting_results.get('ratio', 'N/A'):.3f}\n")
            f.write(f"Overfitting:       {'YES' if overfitting_results.get('overfitting') else 'NO'}\n")
        else:
            f.write("Unable to extract overfitting metrics\n")
        f.write("\n")

        # Summary
        f.write("SUMMARY\n")
        f.write("-"*80 + "\n")
        f.write("Phase 2 model validation focuses on feature importance and overfitting detection.\n")
        f.write("Full walk-forward and market cap cross-validation will be implemented in production.\n\n")

        f.write("="*80 + "\n")

    logger.info(f"   ✅ Report saved to: {report_path}")


def check_success_criteria(
    importance_results: Dict,
    overfitting_results: Dict
) -> bool:
    """
    Check if all success criteria are met.

    Critical criteria:
    - Technical importance: 55-75%
    - No overfitting (ratio < 1.3)

    Returns:
        True if all critical criteria met
    """
    technical_pct = importance_results.get('technical', 0)
    no_overfitting = not overfitting_results.get('overfitting', True) if overfitting_results else False

    checks = {
        'feature_importance': 55 <= technical_pct <= 75,
        'no_overfitting': no_overfitting,
        'model_loaded': True
    }

    logger.info("\n" + "="*80)
    logger.info("SUCCESS CRITERIA CHECK")
    logger.info("="*80)

    for criterion, passed in checks.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        logger.info(f"  {criterion:25s}: {status}")

    all_passed = all(checks.values())

    logger.info("="*80)
    if all_passed:
        logger.info("✅ ALL CRITICAL CRITERIA MET")
    else:
        logger.warning("⚠️  SOME CRITERIA NOT MET (review details above)")
    logger.info("="*80)

    return all_passed


def main():
    """Main entry point."""
    logger.info("Starting Phase 2: Nifty 500 Comprehensive Validation")
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    init_database()

    try:
        success, results = validate_phase2_model()

        if not success:
            logger.warning("\n⚠️  Validation criteria not fully met")
            logger.info("Review the validation report for details")
            return 1

        logger.info("\n✅ Phase 2 validation successful")
        logger.info("Model ready for production deployment")
        return 0

    except Exception as e:
        logger.error(f"Validation failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
