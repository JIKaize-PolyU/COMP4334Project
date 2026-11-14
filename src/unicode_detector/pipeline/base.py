"""Pipeline orchestration: shared context object and stage protocol.

Every stage receives the same mutable :class:`PipelineContext`, contributes
zero or more :class:`LayerFinding` objects, and may enrich the context for
later stages (normalized form, character metadata, skeleton, risk verdict).
The orchestrator runs stages in registration order and assembles the final
:class:`AnalysisResult`.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import Protocol

from unicode_detector.core.char_info import CharInfo
from unicode_detector.core.config import Settings
from unicode_detector.core.models import (
    AnalysisResult,
    LayerFinding,
    RiskLevel,
    VariantRow,
)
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
    analysis_source: str = ""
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
            variants=self._aggregate_variants(ctx),
        )

    @staticmethod
    def _aggregate_variants(ctx: PipelineContext) -> list[VariantRow]:
        """Merge positional findings into one row per suspicious character.

        Rows follow pipeline order; ``caught_by`` lists every rule that
        flagged the character, so readers see both the trigger and every
        stage that intercepted it.
        """
        rows: dict[int, VariantRow] = {}
        for finding in ctx.findings:
            for position in finding.positions:
                if position >= len(ctx.normalized):
                    continue
                row = rows.get(position)
                if row is None:
                    char = ctx.normalized[position]
                    info = (
                        ctx.char_infos[position]
                        if position < len(ctx.char_infos)
                        else None
                    )
                    target = ctx.unicode_data.confusable_target(char)
                    imitates = ""
                    if target:
                        target_name = unicodedata.name(target, "<unnamed>")
                        imitates = f"{target} (U+{ord(target):04X} {target_name})"
                    row = VariantRow(
                        position=position,
                        char=char,
                        code_point=info.code_point if info else f"U+{ord(char):04X}",
                        unicode_name=info.name if info else "<unknown>",
                        imitates=imitates,
                        caught_by=[],
                    )
                    rows[position] = row
                if finding.rule not in row.caught_by:
                    row.caught_by.append(finding.rule)
        return [rows[position] for position in sorted(rows)]

    def analyze_batch(self, texts: list[str]) -> list[AnalysisResult]:
        """Analyze a batch, preserving request order."""
        return [self.analyze(text) for text in texts]
