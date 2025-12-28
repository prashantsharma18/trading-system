#!/usr/bin/env python3
"""
Test new feature categories.

Quick validation script to ensure all new features are working correctly.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline
from lib.features.fundamentals import FundamentalFeatures
from lib.features.analyst import AnalystFeatures
from lib.features.sentiment import SentimentFeatures

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_fundamentals():
    """Test fundamental features."""
    logger.info("\n" + "=" * 80)
    logger.info("TESTING FUNDAMENTAL FEATURES")
    logger.info("=" * 80)

    try:
        df = FundamentalFeatures.load_fundamentals(symbols=["RELIANCE", "TCS", "HDFCBANK"])

        if df.is_empty():
            logger.warning("⚠️  No fundamental data found (run backfill first)")
            return False

        logger.info(f"✅ Loaded fundamentals for {len(df)} stocks")
        logger.info(f"   Columns: {df.columns}")

        # Calculate scores
        df = FundamentalFeatures.calculate_composite_scores(df)
        logger.info(f"   Composite scores calculated")

        # Show sample
        if len(df) > 0:
            sample = df.select(["symbol", "pe_ratio", "roe", "value_score", "quality_score"]).head(3)
            logger.info(f"\n   Sample data:\n{sample}")

        return True

    except Exception as e:
        logger.error(f"❌ Fundamentals test failed: {e}", exc_info=True)
        return False


def test_analyst():
    """Test analyst features."""
    logger.info("\n" + "=" * 80)
    logger.info("TESTING ANALYST FEATURES")
    logger.info("=" * 80)

    try:
        df = AnalystFeatures.load_analyst_data(symbols=["RELIANCE", "TCS", "HDFCBANK"])

        if df.is_empty():
            logger.warning("⚠️  No analyst data found (MoneyControl mapping needed)")
            return False

        logger.info(f"✅ Loaded analyst data for {len(df)} stocks")
        logger.info(f"   Columns: {df.columns}")

        return True

    except Exception as e:
        logger.error(f"❌ Analyst test failed: {e}", exc_info=True)
        return False


def test_sentiment():
    """Test sentiment features."""
    logger.info("\n" + "=" * 80)
    logger.info("TESTING SENTIMENT FEATURES")
    logger.info("=" * 80)

    try:
        df = SentimentFeatures.load_sentiment_data(
            symbols=["RELIANCE", "TCS", "HDFCBANK"],
            start_date=datetime.now() - timedelta(days=30)
        )

        if df.is_empty():
            logger.warning("⚠️  No sentiment data found (run backfill first)")
            return False

        logger.info(f"✅ Loaded {len(df)} sentiment records")

        # Aggregate
        agg = SentimentFeatures.aggregate_sentiment(df, lookback_days=7)
        logger.info(f"   Aggregated for {len(agg)} stocks")

        # Show sample
        if len(agg) > 0:
            sample = agg.select(["symbol", "sentiment_avg", "sentiment_momentum", "news_volume"]).head(3)
            logger.info(f"\n   Sample data:\n{sample}")

        return True

    except Exception as e:
        logger.error(f"❌ Sentiment test failed: {e}", exc_info=True)
        return False


def test_integrated_pipeline():
    """Test integrated feature pipeline."""
    logger.info("\n" + "=" * 80)
    logger.info("TESTING INTEGRATED FEATURE PIPELINE")
    logger.info("=" * 80)

    try:
        pipeline = FeaturePipeline()

        # Generate features for one stock with all categories
        end_date = datetime.now()
        start_date = end_date - timedelta(days=60)

        logger.info("Generating features for RELIANCE with all categories...")

        # Use generate_all_features to include cross-asset, fundamentals, analyst, sentiment
        df = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=["RELIANCE"],
            include_cross_asset=True,
            include_regime=True,
            include_fundamentals=True,
            include_analyst=True,
            include_sentiment=True
        )

        if df.is_empty():
            logger.error("No features generated")
            return False

        logger.info(f"✅ Generated {len(df.columns)} features for RELIANCE")
        logger.info(f"   Rows: {len(df)}")

        # Check which feature categories are present
        has_technical = "rsi_14" in df.columns
        has_fundamental = "pe_ratio" in df.columns or "value_score" in df.columns
        has_analyst = "analyst_sentiment" in df.columns
        has_sentiment = "sentiment_avg" in df.columns
        has_cross_asset = "global_sentiment" in df.columns

        logger.info("\n   Feature categories present:")
        logger.info(f"   • Technical: {'✅' if has_technical else '❌'}")
        logger.info(f"   • Cross-asset: {'✅' if has_cross_asset else '❌'}")
        logger.info(f"   • Fundamentals: {'✅' if has_fundamental else '❌'}")
        logger.info(f"   • Analyst: {'✅' if has_analyst else '❌'}")
        logger.info(f"   • Sentiment: {'✅' if has_sentiment else '❌'}")

        return True

    except Exception as e:
        logger.error(f"❌ Pipeline test failed: {e}", exc_info=True)
        return False


def main():
    """Run all tests."""
    logger.info("=" * 80)
    logger.info("NEW FEATURES VALIDATION TEST")
    logger.info("=" * 80)

    try:
        # Initialize database
        init_database()

        # Run tests
        results = {
            "Fundamentals": test_fundamentals(),
            "Analyst": test_analyst(),
            "Sentiment": test_sentiment(),
            "Integrated Pipeline": test_integrated_pipeline(),
        }

        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("TEST RESULTS SUMMARY")
        logger.info("=" * 80)

        for test_name, passed in results.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            logger.info(f"{test_name:.<40} {status}")

        passed_count = sum(results.values())
        total_count = len(results)

        logger.info("=" * 80)
        logger.info(f"Tests passed: {passed_count}/{total_count}")

        if passed_count == total_count:
            logger.info("✅ ALL TESTS PASSED!")
        else:
            logger.warning(f"⚠️  Some tests failed - check if data is backfilled")

        logger.info("=" * 80)

        return 0 if passed_count == total_count else 1

    except Exception as e:
        logger.error(f"\n❌ Test suite failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
