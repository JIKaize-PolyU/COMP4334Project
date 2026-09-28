"""Pluggable classifiers for the final pipeline layer (optional)."""

from unicode_detector.classifiers.base import BaseClassifier, NullClassifier

__all__ = ["BaseClassifier", "NullClassifier"]
