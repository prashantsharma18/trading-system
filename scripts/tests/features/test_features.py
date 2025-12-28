#!/usr/bin/env python3
"""
Test feature generation with real market data.

Generates technical features for a few stocks to verify the pipeline works.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import logging
from datetime import datetime, timedelta

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Test feature generation."""
    logger.info("=" * 80)
    logger.info("FEATURE GENERATION TEST")
    logger.info("=" * 80)

    try:
        # Initialize database
        logger.info("\n1. Initializing database...")
        init_database()

        # Create feature pipeline
        logger.info("\n2. Creating feature pipeline...")
        pipeline = FeaturePipeline()

        # Test with RELIANCE (we know it has data)
        symbol = "RELIANCE"
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)

        logger.info(f"\n3. Generating features for {symbol}")
        logger.info(f"   Date range: {start_date.date()} to {end_date.date()}")

        features_df = pipeline.generate_features_for_stock(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date
        )

        if features_df.is_empty():
            logger.error(f"❌ No features generated for {symbol}")
            return 1

        logger.info(f"\n✅ Generated {len(features_df)} rows of features")
        logger.info(f"   Columns: {len(features_df.columns)}")
        logger.info(f"   Feature names (first 20):")
        for col in features_df.columns[:20]:
            logger.info(f"     - {col}")

        # Show sample
        logger.info(f"\n   Sample data (first 5 rows, select columns):")
        sample_cols = ['time', 'symbol', 'close', 'volume', 'rsi_14', 'macd', 'bb_upper', 'atr_14']
        available_cols = [col for col in sample_cols if col in features_df.columns]

        if available_cols:
            print(features_df.select(available_cols).head())
        else:
            logger.warning("Sample columns not available, showing first 10 columns:")
            print(features_df.select(features_df.columns[:10]).head())

        logger.info("\n" + "=" * 80)
        logger.info("✅ FEATURE GENERATION TEST PASSED")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error(f"\n❌ Feature generation failed: {e}", exc_info=True)
        return 1

    finally:
        close_database()


if __name__ == "__main__":
    sys.exit(main())
