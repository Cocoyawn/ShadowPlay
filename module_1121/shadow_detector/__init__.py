"""Real-time shadow contour extraction for projected games."""

from .core import DetectorConfig, ShadowDetector, ShadowObservation
from .geometry import PerspectiveMapper

__all__ = [
    "DetectorConfig",
    "PerspectiveMapper",
    "ShadowDetector",
    "ShadowObservation",
]

