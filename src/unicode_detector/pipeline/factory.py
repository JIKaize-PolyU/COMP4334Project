"""Factory wiring the default DetectionPipeline from Settings.

Loads Unicode data, the watchlist, and the regex rule store once, then
builds the stage chain L1 -> L6. Both the CLI and the FastAPI service call
:func:`create_default_pipeline` so every entry point shares identical
detection behavior.
"""

from __future__ import annotations

import logging

from unicode_detector.classifiers.base import BaseClassifier, NullClassifier
from unicode_detector.core.config import Settings
from unicode_detector.core.rules import RegexRuleStore
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.core.watchlist import Watchlist
from unicode_detector.pipeline.base import DetectionPipeline, PipelineContext
from unicode_detector.pipeline.stage_classifier import ClassifierStage
from unicode_detector.pipeline.stage_normalization import NormalizationStage
from unicode_detector.pipeline.stage_regex_rules import RegexRuleStage
from unicode_detector.pipeline.stage_risk import RiskAggregationStage
from unicode_detector.pipeline.stage_script_mixing import ScriptMixingStage
from unicode_detector.pipeline.stage_skeleton_match import SkeletonMatchStage

logger = logging.getLogger(__name__)


def build_classifier(settings: Settings) -> BaseClassifier:
    """Instantiate the configured classifier, or the passthrough default."""
    if not settings.bert_enabled:
        return NullClassifier()
    if settings.bert_backend == "local":
        from unicode_detector.classifiers.local_bert import LocalBertClassifier

        return LocalBertClassifier(
            settings.bert_model_name, settings.bert_malicious_threshold
        )
    from unicode_detector.classifiers.http_bert import HttpBertClassifier

    return HttpBertClassifier(
        settings.bert_endpoint,
        settings.bert_timeout_seconds,
        settings.bert_malicious_threshold,
    )


def create_default_pipeline(settings: Settings | None = None) -> DetectionPipeline:
    """Build the standard six-stage pipeline with all shared stores loaded."""
    settings = settings or Settings()

    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()

    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()

    rule_store = RegexRuleStore(settings.rules_path)
    rule_store.load()

    classifier = build_classifier(settings)

    def make_context(text: str) -> PipelineContext:
        """Bind the shared stores; only the input text varies per call."""
        return PipelineContext(
            original=text,
            settings=settings,
            unicode_data=unicode_data,
            watchlist=watchlist,
            rule_store=rule_store,
        )

    stages = [
        NormalizationStage(),
        ScriptMixingStage(),
        SkeletonMatchStage(),
        RegexRuleStage(),
        ClassifierStage(classifier),
        RiskAggregationStage(),
    ]
    pipeline = DetectionPipeline(stages, make_context)
    # Expose the shared stores so entry points (service admin API, CLI,
    # tests) can manage the watchlist and rules through the same instances
    # the pipeline reads from.
    pipeline.settings = settings
    pipeline.unicode_data = unicode_data
    pipeline.watchlist = watchlist
    pipeline.rule_store = rule_store
    return pipeline
