"""Shared Pydantic models exchanged between pipeline stages and entry points."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    """Coarse risk verdict produced by the aggregation stage."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


#: Numeric ordering used when aggregating findings into a single verdict.
RISK_ORDER: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
}


class LayerFinding(BaseModel):
    """One explainable observation produced by a pipeline stage.

    Attributes:
        layer: Identifier of the stage that produced the finding,
            e.g. ``script_mixing``, ``skeleton_match``, ``regex_rule``, ``bert``.
        rule: Name of the concrete rule that fired; shown to end users.
        positions: Offsets (into the original string) of suspicious characters.
        evidence: Human-readable explanation of why the rule fired.
    """

    layer: str
    rule: str
    positions: list[int] = Field(default_factory=list)
    evidence: str = ""


class AnalysisResult(BaseModel):
    """Full per-string analysis returned by the pipeline."""

    text: str
    normalized: str
    skeleton: str | None = None
    scripts: list[str] = Field(default_factory=list)
    risk: RiskLevel = RiskLevel.LOW
    findings: list[LayerFinding] = Field(default_factory=list)
    matched_trusted_name: str | None = None


class AnalyzeRequest(BaseModel):
    """Batch request accepted by the REST API and the CLI batch command."""

    texts: list[str] = Field(min_length=1)


class AnalyzeBatchResponse(BaseModel):
    """Batch response wrapper; keeps results aligned with request order."""

    results: list[AnalysisResult]
