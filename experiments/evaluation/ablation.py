"""Ablation study: quantify each detection stage's contribution.

Runs the evaluation data through five variants of the combined method D:

- ``D_full`` -- all stages enabled (reference).
- ``D_no_L1`` -- L1 normalization replaced by a passthrough control that
  hands the raw input to later stages (no punycode decoding, no case
  folding/NFKC, no invisible-character finding). Later stages still need
  per-character metadata, so the control only fills that in.
- ``D_no_L2`` -- L2 script mixing removed.
- ``D_no_L3`` -- L3 skeleton matching removed (also disables trusted-name
  matching, the strongest signal).
- ``D_no_L4`` -- L4 regex blocklist removed.

Each variant is scored on the core dataset (comparable with earlier
snapshots) and on the combined set (core + stage-coverage suite), where
the L1 and L4 families make every stage's contribution visible.

Output: ``experiments/results/ablation.csv`` with precision/recall/F1/FPR
per dataset and variant.
"""

from __future__ import annotations

import logging

from unicode_detector.core.char_info import describe_characters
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

from experiments.evaluation.runner import (
    RESULTS_DIR,
    STAGE_SUITE_PATH,
    load_dataset,
    write_csv,
)

logger = logging.getLogger(__name__)

_FLAGGED = {RiskLevel.MEDIUM, RiskLevel.HIGH}

#: Variant name -> stages removed from the default chain.
VARIANTS: dict[str, frozenset[str]] = {
    "D_full": frozenset(),
    "D_no_L1": frozenset({"L1"}),
    "D_no_L2": frozenset({"L2"}),
    "D_no_L3": frozenset({"L3"}),
    "D_no_L4": frozenset({"L4"}),
}


class PassthroughNormalizationStage:
    """Ablation control for L1: forward the raw input unchanged.

    This is not a detection capability; it exists so that removing L1
    still leaves later stages with the context fields they read.
    """

    name = "normalization_disabled"

    def run(self, ctx: PipelineContext) -> None:
        ctx.normalized = ctx.original
        ctx.char_infos = describe_characters(ctx.original, ctx.unicode_data.script_of)


def build_variant(disabled: frozenset[str], settings: Settings | None = None) -> DetectionPipeline:
    """Build a pipeline variant with the ``disabled`` stages (L1-L4) removed.

    Args:
        disabled: Stage labels to remove, e.g. ``frozenset({"L2"})``.
        settings: Optional settings (tests redirect writable stores).
    """
    settings = settings or Settings()
    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()
    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()
    rule_store = RegexRuleStore(settings.rules_path)
    rule_store.load()

    stages = [
        PassthroughNormalizationStage() if "L1" in disabled else NormalizationStage()
    ]
    if "L2" not in disabled:
        stages.append(ScriptMixingStage())
    if "L3" not in disabled:
        stages.append(SkeletonMatchStage())
    if "L4" not in disabled:
        stages.append(RegexRuleStage())
    stages.append(RiskAggregationStage())

    def make_context(text: str) -> PipelineContext:
        return PipelineContext(
            original=text,
            settings=settings,
            unicode_data=unicode_data,
            watchlist=watchlist,
            rule_store=rule_store,
        )

    return DetectionPipeline(stages, make_context)


def evaluation_sets() -> dict[str, list[dict]]:
    """Return the core dataset and the combined (core + suite) set."""
    core = load_dataset()
    return {"core": core, "combined": core + load_dataset(STAGE_SUITE_PATH)}


def run_ablation() -> list[dict]:
    """Score each pipeline variant over the core and combined sets."""
    pipelines = {name: build_variant(disabled) for name, disabled in VARIANTS.items()}
    table = []
    for dataset_name, rows in evaluation_sets().items():
        labels = [row["label"] for row in rows]
        for name, pipeline in pipelines.items():
            flags = [pipeline.analyze(row["text"]).risk in _FLAGGED for row in rows]
            metrics = compute_binary_metrics(labels, flags)
            table.append({"dataset": dataset_name, "variant": name, **metrics.to_dict()})
            logger.info(
                "%s/%s: P=%.3f R=%.3f F1=%.3f FPR=%.3f",
                dataset_name, name, metrics.precision, metrics.recall,
                metrics.f1, metrics.fpr,
            )
    return table


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    table = run_ablation()
    write_csv(RESULTS_DIR / "ablation.csv", table)


if __name__ == "__main__":
    main()
