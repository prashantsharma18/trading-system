#!/usr/bin/env python3
"""
Generate stock recommendations using Phase 2 model.

Loads the trained Phase 2 Nifty 500 model and generates predictions
for the latest available data.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

import logging
from datetime import datetime, timedelta
from pathlib import Path

from lib.database import init_database, close_database
from lib.features.pipeline import FeaturePipeline
from lib.config.liquidity_filter import LiquidityFilter
from strategies.gbdt import GBDTStrategy

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def generate_predictions():
    """Generate predictions using Phase 2 model."""
    logger.info("=" * 80)
    logger.info("PHASE 2: GENERATE STOCK RECOMMENDATIONS")
    logger.info("=" * 80)
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    init_database()

    try:
        # 1. Load Phase 2 model
        logger.info("1. Loading Phase 2 model...")
        model_path = Path("/app/models/saved/gbdt_nifty500_phase2.pkl")

        if not model_path.exists():
            logger.error(f"❌ Model not found: {model_path}")
            logger.error("   Run training first: python scripts/training/train_gbdt_nifty500.py")
            return None

        strategy = GBDTStrategy(config={})
        strategy.load_model(str(model_path))
        logger.info(f"   ✅ Model loaded from: {model_path}")
        logger.info(f"   Features: {len(strategy.feature_names)}")
        logger.info(f"   Forecast horizon: {strategy.config.get('forecast_horizon', 5)} days")

        # 2. Get top 250 liquid stocks (same as training)
        logger.info("\n2. Loading top 250 liquid stocks...")
        liquidity_filter = LiquidityFilter(lookback_days=60)
        symbols = liquidity_filter.get_liquid_stocks(
            index_name='NIFTY 500',
            top_n=250,
            min_volume=100_000,
            min_market_cap=1000
        )
        logger.info(f"   ✅ Loaded {len(symbols)} stocks")

        # 3. Generate features for latest date
        logger.info("\n3. Generating features...")

        # Get latest date with sufficient lookback
        end_date = datetime.now()
        start_date = end_date - timedelta(days=300)  # 300-day lookback for features

        pipeline = FeaturePipeline()

        features_df = pipeline.generate_all_features(
            start_date=start_date,
            end_date=end_date,
            symbols=symbols,
            include_cross_asset=True,
            include_regime=False,
            include_fundamentals=True,
            include_analyst=False,
            include_sentiment=False
        )

        if features_df.is_empty():
            logger.error("❌ No features generated")
            return None

        logger.info(f"   ✅ Generated features")
        logger.info(f"   Rows: {len(features_df):,}")
        logger.info(f"   Columns: {len(features_df.columns)}")

        # 4. Get latest date
        latest_date = features_df['time'].max()
        logger.info(f"\n4. Filtering to latest date: {latest_date}")

        latest_features = features_df.filter(features_df['time'] == latest_date)
        logger.info(f"   ✅ {len(latest_features)} stocks with features on {latest_date}")

        # 5. Generate predictions
        logger.info("\n5. Generating predictions...")
        signals = strategy.generate_signals(latest_features, latest_date)

        if signals is None or len(signals) == 0:
            logger.warning("⚠️  No signals generated")
            return None

        # Convert list of dicts to Polars DataFrame
        import polars as pl
        signals_df = pl.DataFrame(signals)

        # Filter to BUY signals only
        buy_signals = signals_df.filter(pl.col('signal_type') == 'BUY')
        logger.info(f"   ✅ Generated {len(buy_signals)} BUY signals")

        # 6. Display recommendations
        logger.info("\n" + "=" * 80)
        logger.info("TOP STOCK RECOMMENDATIONS")
        logger.info("=" * 80)
        logger.info(f"\nForecast Date: {latest_date}")
        logger.info(f"Holding Period: {strategy.config.get('forecast_horizon', 5)} days")
        logger.info(f"Total BUY signals: {len(buy_signals)}\n")

        if len(buy_signals) > 0:
            # Sort by confidence (higher confidence = better prediction)
            buy_signals = buy_signals.sort('confidence', descending=True)

            logger.info(f"{'Rank':<6}{'Symbol':<12}{'Confidence':<12}{'Weight':<12}{'Stop Loss':<12}{'Take Profit':<12}")
            logger.info("-" * 80)

            for i, row in enumerate(buy_signals.head(20).iter_rows(named=True), 1):
                symbol = row.get('symbol', 'N/A')
                confidence = row.get('confidence', 0) or 0
                weight = row.get('target_weight', 0) or 0
                stop_loss = row.get('stop_loss', None)
                take_profit = row.get('take_profit', None)

                # Format stop_loss and take_profit
                sl_str = f"{stop_loss:>6.2%}" if stop_loss is not None else "  N/A  "
                tp_str = f"{take_profit:>6.2%}" if take_profit is not None else "  N/A  "

                logger.info(
                    f"{i:<6}{symbol:<12}{confidence:>6.2f}{'':>6}"
                    f"{weight:>6.2%}{'':>6}{sl_str}{'':>6}{tp_str}{'':>6}"
                )

            logger.info("\n" + "=" * 80)
            logger.info("PORTFOLIO SUMMARY")
            logger.info("=" * 80)

            total_weight = buy_signals['target_weight'].sum()
            avg_confidence = buy_signals['confidence'].mean()

            logger.info(f"\nTotal signals: {len(buy_signals)}")
            logger.info(f"Total weight: {total_weight:.2%}")
            logger.info(f"Avg confidence: {avg_confidence:.2f}")
            logger.info(f"\nRecommendation: Invest in top {min(20, len(buy_signals))} stocks")

            # Save to CSV (drop metadata column if it exists - it contains nested data)
            output_file = Path("/home/psharma/trading-system/reports/phase2_recommendations.csv")

            # Drop columns that can't be serialized to CSV
            columns_to_drop = []
            if 'metadata' in buy_signals.columns:
                columns_to_drop.append('metadata')

            if columns_to_drop:
                buy_signals_csv = buy_signals.drop(columns_to_drop)
            else:
                buy_signals_csv = buy_signals

            buy_signals_csv.write_csv(str(output_file))
            logger.info(f"\n✅ Recommendations saved to: {output_file}")

        else:
            logger.warning("⚠️  No BUY signals generated for latest date")

        logger.info("\n" + "=" * 80)

        return buy_signals

    except Exception as e:
        logger.error(f"❌ Prediction generation failed: {e}", exc_info=True)
        return None

    finally:
        close_database()


def main():
    """Main entry point."""
    signals = generate_predictions()

    if signals is None or len(signals) == 0:
        logger.error("\n❌ Failed to generate predictions")
        return 1

    logger.info("\n✅ Predictions generated successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
