"""
Feature engineering modules for trading strategies.

This package provides point-in-time correct feature generation:
- Technical indicators (price/volume)
- Cross-asset features
- Regime detection
- Feature pipeline orchestration
"""

from lib.features.price_volume import TechnicalFeatures

__all__ = [
    "TechnicalFeatures",
]

# Import other modules as they're created
try:
    from lib.features.cross_asset import CrossAssetFeatures
    __all__.append("CrossAssetFeatures")
except ImportError:
    pass

try:
    from lib.features.regime import RegimeDetector
    __all__.append("RegimeDetector")
except ImportError:
    pass

try:
    from lib.features.pipeline import FeaturePipeline
    __all__.append("FeaturePipeline")
except ImportError:
    pass
