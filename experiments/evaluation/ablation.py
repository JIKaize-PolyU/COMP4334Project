"""Ablation study: quantify each detection stage's contribution.

Runs the dataset through three pipeline variants of the combined method D:

- ``D_full`` -- all stages enabled (reference).
- ``D_no_script_mixing`` -- stage L2 removed.
- ``D_no_skeleton_match`` -- stage L3 removed (also disables trusted-name
  matching, the strongest signal; expected to hurt recall most).

Output: ``experiments/results/ablation.csv`` with precision/recall/F1/FPR
per variant.
"""

from __future__ import annotations

import logging
from functools import partial

from unicode_detector.core.config import Settings
from unicode_detector.core.metrics import compute_binary_metrics
from unicode_detector.core.models import RiskLevel
from unicode_detector.core.rules import RegexRuleStore
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.core.watchlist import Watchlist
from unicode_detector.pipeline.base import DetectionPipeline, PipelineContext
from unicode_detector.pipeline.stage_normalization import NormalizationStage
from unicode_detector.pipeline.stage_regex_rules import RegexRuleStage
from unicode_detector.pipeline.stage_risk import RiskAggregationStage
from unicode_detector.pipeline.stage_script_mixing import ScriptMixingStage
from unicode_detector.pipeline.stage_skeleton_match import SkeletonMatchStage

from experiments.evaluation.runner import RESULTS_DIR, load_dataset, write_csv

logger = logging.getLogger(__name__)

_FLAGGED = {RiskLevel.MEDIUM, RiskLevel.HIGH}


def _build_variant(include_script_mixing: bool, include_skeleton: bool) -> DetectionPipeline:
    """Build a pipeline variant with selected stages removed."""
    settings = Settings()
    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()
    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()
    rule_store = RegexRuleStore(settings.rules_path)
    rule_store.load()

    stages = [NormalizationStage()]
    if include_script_mixing:
        stages.append(ScriptMixingStage())
    if include_skeleton:
        stages.append(SkeletonMatchStage())
    stages.extend([RegexRuleStage(), RiskAggregationStage()])

    def make_context(text: str) -> PipelineContext:
        return PipelineContext(
            original=text,
            settings=settings,
            unicode_data=unicode_data,
            watchlist=watchlist,
            rule_store=rule_store,
        )

    return DetectionPipeline(stages, make_context)


def run_ablation() -> list[dict]:
    """Score each pipeline variant over the dataset."""
    rows = load_dataset()
    labels = [row["label"] for row in rows]
    variants = {
        "D_full": _build_variant(True, True),
        "D_no_script_mixing": _build_variant(False, True),
        "D_no_skeleton_match": _build_variant(True, False),
    }
    table = []
    for name, pipeline in variants.items():
        flags = [pipeline.analyze(row["text"]).risk in _FLAGGED for row in rows]
        metrics = compute_binary_metrics(labels, flags)
        table.append({"variant": name, **metrics.to_dict()})
        logger.info(
            "%s: P=%.3f R=%.3f F1=%.3f FPR=%.3f",
            name, metrics.precision, metrics.recall, metrics.f1, metrics.fpr,
        )
    return table


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    table = run_ablation()
    write_csv(RESULTS_DIR / "ablation.csv", table)


if __name__ == "__main__":
    main()
