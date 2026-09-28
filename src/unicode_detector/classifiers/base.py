"""Classifier protocol for the final, optional pipeline layer.

The detector ships with a rule-based core; a BERT-style classifier can be
attached as the last layer without changing any stage code. Two adapters
are provided:

- :class:`unicode_detector.classifiers.http_bert.HttpBertClassifier` calls a
  remote open-source guard model API.
- :class:`unicode_detector.classifiers.local_bert.LocalBertClassifier` runs a
  local transformers model.

:class:`NullClassifier` is the default passthrough used when the feature is
disabled.
"""

from __future__ import annotations

from typing import Protocol

from unicode_detector.core.models import LayerFinding


class BaseClassifier(Protocol):
    """Contract every pluggable classifier must satisfy."""

    def classify(self, text: str) -> LayerFinding | None:
        """Return a finding if the text looks malicious, else ``None``."""
        ...


class NullClassifier:
    """Passthrough classifier used when the BERT layer is disabled."""

    def classify(self, text: str) -> LayerFinding | None:
        return None
