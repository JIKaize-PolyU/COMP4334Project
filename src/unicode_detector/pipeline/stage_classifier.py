"""L5 -- Optional classifier stage (final pipeline layer).

Wraps a pluggable classifier (e.g. an open-source guard BERT served over
HTTP, or a local transformers model). The default ``NullClassifier`` is a
passthrough, so the pipeline behaves identically with no classifier
configured. Classifier failures fail open (logged, no finding) so a broken
endpoint never blocks detection.
"""

from __future__ import annotations

import logging

from unicode_detector.classifiers.base import BaseClassifier
from unicode_detector.pipeline.base import PipelineContext

LAYER = "bert"
logger = logging.getLogger(__name__)


class ClassifierStage:
    """Stage L5: run the optional classifier and append its finding."""

    name = LAYER

    def __init__(self, classifier: BaseClassifier) -> None:
        self._classifier = classifier

    def run(self, ctx: PipelineContext) -> None:
        try:
            finding = self._classifier.classify(ctx.normalized)
        except Exception:  # fail open: never break detection on model errors
            logger.exception("Classifier stage failed; continuing without it")
            return
        if finding is not None:
            ctx.findings.append(finding)
