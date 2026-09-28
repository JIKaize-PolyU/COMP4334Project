"""Pipeline orchestration: shared context object and stage protocol.

Every stage receives the same mutable :class:`PipelineContext`, contributes
zero or more :class:`LayerFinding` objects, and may enrich the context for
later stages (normalized form, character metadata, skeleton, risk verdict).
The orchestrator runs stages in registration order and assembles the final
:class:`AnalysisResult`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from unicode_detector.core.char_info import CharInfo
from unicode_detector.core.config import Settings
from unicode_detector.core.models import AnalysisResult, LayerFinding, RiskLevel
from unicode_detector.core.rules import RegexRuleStore
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.core.watchlist import Watchlist


@dataclass
class PipelineContext:
    """Mutable state threaded through all stages for one input string."""

    original: str
    settings: Settings
    unicode_data: UnicodeData
    watchlist: Watchlist | None = None
    rule_store: RegexRuleStore | None = None

    # Filled in by stages as the pipeline progresses.
    normalized: str = ""
    char_infos: list[CharInfo] = field(default_factory=list)
    scripts: list[str] = field(default_factory=list)
    skeleton: str | None = None
    matched_trusted_name: str | None = None
    risk: RiskLevel = RiskLevel.LOW
    findings: list[LayerFinding] = field(default_factory=list)


class PipelineStage(Protocol):
    """Contract implemented by every detection stage."""

    name: str

    def run(self, ctx: PipelineContext) -> None:
        """Inspect ``ctx`` and append findings (and derived fields) in place."""
        ...


class DetectionPipeline:
    """Runs an ordered list of stages over one string at a time."""

    def __init__(self, stages: list[PipelineStage], context_factory) -> None:
        self._stages = stages
        self._context_factory = context_factory

    @property
    def stage_names(self) -> list[str]:
        return [stage.name for stage in self._stages]

    def analyze(self, text: str) -> AnalysisResult:
        """Analyze one string and return the full explainable result."""
        ctx = self._context_factory(text)
        for stage in self._stages:
            stage.run(ctx)
        return AnalysisResult(
            text=ctx.original,
            normalized=ctx.normalized,
            skeleton=ctx.skeleton,
            scripts=ctx.scripts,
            risk=ctx.risk,
            findings=ctx.findings,
            matched_trusted_name=ctx.matched_trusted_name,
        )

    def analyze_batch(self, texts: list[str]) -> list[AnalysisResult]:
        """Analyze a batch, preserving request order."""
        return [self.analyze(text) for text in texts]
