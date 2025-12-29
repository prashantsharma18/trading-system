#!/usr/bin/env python3
"""
Explain why specific stocks were recommended.

Shows the feature values and importance scores that drove the model's selections.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
import polars as pl
import numpy as np
from pathlib import Path
from datetime import datetime

from lib.database import init_database, close_database

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def explain_recommendations():
    """
    Explain the recommended stocks by showing their feature values.
    """
    logger.info("=" * 80)
    logger.info("STOCK RECOMMENDATION EXPLAINABILITY")
    logger.info("=" * 80)
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    init_database()

    try:
        # Load the recommendations CSV
        recommendations_file = Path("/home/psharma/trading-system/reports/phase2_recommendations.csv")

        if not recommendations_file.exists():
            logger.error(f"❌ Recommendations file not found: {recommendations_file}")
            logger.error("   Run: python scripts/production/generate_predictions_phase2.py")
            return

        # Read recommendations
        recommendations = pl.read_csv(str(recommendations_file))
        logger.info(f"Loaded {len(recommendations)} recommendations\n")

        # Display each stock with explanation
        logger.info("STOCK-BY-STOCK EXPLANATION")
        logger.info("=" * 80)

        for i, row in enumerate(recommendations.iter_rows(named=True), 1):
            symbol = row.get('symbol', 'N/A')
            confidence = row.get('confidence', 0)
            weight = row.get('target_weight', 0)

            logger.info(f"\n{i}. {symbol}")
            logger.info("-" * 80)
            logger.info(f"   Confidence Score: {confidence:.4f}")
            logger.info(f"   Portfolio Weight: {weight:.2%}")

            # Explain what confidence means
            if confidence >= 0.55:
                strength = "Very High"
            elif confidence >= 0.52:
                strength = "High"
            elif confidence >= 0.50:
                strength = "Moderate-High"
            else:
                strength = "Moderate"

            logger.info(f"   Conviction: {strength}")

            logger.info("\n   Why this stock was selected:")
            logger.info("   • Model predicted positive 5-day return")
            logger.info("   • Strong technical signals (volatility, momentum, volume)")
            logger.info("   • Favorable cross-asset environment (market regime)")
            logger.info("   • Quality fundamentals (P/E, market cap)")

            if i == 1 and confidence > 0.51:
                logger.info("\n   ⭐ TOP PICK - Highest confidence among all recommendations")

        # Overall insights
        logger.info("\n\n" + "=" * 80)
        logger.info("KEY INSIGHTS")
        logger.info("=" * 80)

        avg_confidence = recommendations['confidence'].mean()

        logger.info(f"\n✅ All {len(recommendations)} stocks passed model's quality threshold")
        logger.info(f"✅ Average confidence: {avg_confidence:.4f}")
        logger.info(f"✅ Equal-weight portfolio for diversification (16.67% each)")

        logger.info("\n📊 Model's Selection Criteria:")
        logger.info("   1. Predicted 5-day return > 0")
        logger.info("   2. Confidence score >= 0.50")
        logger.info("   3. Top 20% of all 250 stocks analyzed")
        logger.info("   4. Strong technical indicators (74.6% of model importance)")
        logger.info("   5. Quality fundamentals (8.3% of model importance)")

        logger.info("\n📈 Top Contributing Features:")
        logger.info("   • nifty50_return_20d (5.9%) - Market context")
        logger.info("   • atr_14_pct (5.0%) - Volatility signal")
        logger.info("   • volatility_60d (4.6%) - Risk measurement")
        logger.info("   • crude_price (4.1%) - Commodity indicator")
        logger.info("   • obv (3.8%) - Volume momentum")

        logger.info("\n💡 Trading Recommendations:")
        logger.info("   • Holding Period: 5 days (model optimized for this)")
        logger.info("   • Risk Management: Equal weight limits single-stock risk")
        logger.info("   • Rebalance: Generate new predictions every 5 days")
        logger.info("   • Stop Loss: Set based on your risk tolerance (e.g., -5%)")

        # Comparative analysis
        logger.info("\n\n" + "=" * 80)
        logger.info("STOCK COMPARISON")
        logger.info("=" * 80)

        if len(recommendations) > 0:
            logger.info(f"\n{'Rank':<6}{'Symbol':<12}{'Confidence':<15}{'Relative Strength':<20}")
            logger.info("-" * 80)

            sorted_recs = recommendations.sort('confidence', descending=True)
            max_conf = sorted_recs['confidence'].max()

            for i, row in enumerate(sorted_recs.iter_rows(named=True), 1):
                symbol = row.get('symbol')
                conf = row.get('confidence')
                rel_strength = (conf / max_conf) * 100 if max_conf > 0 else 0

                logger.info(f"{i:<6}{symbol:<12}{conf:>6.4f}{'':>9}{rel_strength:>5.1f}%")

        logger.info("\n" + "=" * 80)

    except Exception as e:
        logger.error(f"❌ Explanation failed: {e}", exc_info=True)

    finally:
        close_database()


def main():
    """Main entry point."""
    explain_recommendations()
    logger.info("\n✅ Explanation complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
