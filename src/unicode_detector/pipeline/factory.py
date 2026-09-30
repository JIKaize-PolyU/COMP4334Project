"""Factory wiring the default DetectionPipeline from Settings.

Loads Unicode data, the watchlist, and the regex rule store once, then
builds the stage chain L1 -> L4 + risk aggregation. Both the CLI and the
FastAPI service call :func:`create_default_pipeline` so every entry point
shares identical detection behavior.

There is deliberately no automatic LLM/classifier stage: the manual LLM
review (``unicode_detector.review``) runs only on explicit user request.
"""

from __future__ import annotations

import logging

from unicode_detector.core.config import Settings
from unicode_detector.core.rules import RegexRuleStore
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.core.watchlist import Watchlist
from unicode_detector.pipeline.base import DetectionPipeline, PipelineContext
from unicode_detector.pipeline.stage_normalization import NormalizationStage
from unicode_detector.pipeline.stage_regex_rules import RegexRuleStage
from unicode_detector.pipeline.stage_risk import RiskAggregationStage
from unicode_detector.pipeline.stage_script_mixing import ScriptMixingStage
from unicode_detector.pipeline.stage_skeleton_match import SkeletonMatchStage

logger = logging.getLogger(__name__)


def create_default_pipeline(settings: Settings | None = None) -> DetectionPipeline:
    """Build the standard five-stage pipeline with all shared stores loaded."""
    settings = settings or Settings()

    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()

    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()

    rule_store = RegexRuleStore(settings.rules_path)
    rule_store.load()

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
