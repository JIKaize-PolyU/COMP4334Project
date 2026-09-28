"""Layered Unicode homoglyph attack detector (COMP 4334 course project).

This package is the single source of truth for detection logic. The CLI,
the FastAPI service (and therefore the browser extension) all build their
pipeline through :func:`create_default_pipeline`.
"""

from unicode_detector.pipeline.base import DetectionPipeline
from unicode_detector.pipeline.factory import create_default_pipeline

__all__ = ["DetectionPipeline", "create_default_pipeline"]
__version__ = "0.1.0"
