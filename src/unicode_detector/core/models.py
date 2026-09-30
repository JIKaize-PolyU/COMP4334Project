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
            e.g. ``script_mixing``, ``skeleton_match``, ``regex_rule``.
        rule: Name of the concrete rule that fired; shown to end users.
        positions: Offsets (into the original string) of suspicious characters.
        evidence: Human-readable explanation of why the rule fired.
    """

    layer: str
    rule: str
    positions: list[int] = Field(default_factory=list)
    evidence: str = ""


class VariantRow(BaseModel):
    """One suspicious character, aggregated across findings.

    This is the presentation-oriented view shared by the admin dashboard
    and the extension's hover card: which character triggered, what it
    imitates, and which pipeline stages caught it.
    """

    position: int
    char: str
    code_point: str  # e.g. "U+0430"
    unicode_name: str  # e.g. "CYRILLIC SMALL LETTER A"
    imitates: str  # e.g. "a (U+0061)"; empty when not a confusable
    caught_by: list[str] = Field(default_factory=list)  # rule names


class AnalysisResult(BaseModel):
    """Full per-string analysis returned by the pipeline."""

    text: str
    normalized: str
    skeleton: str | None = None
    scripts: list[str] = Field(default_factory=list)
    risk: RiskLevel = RiskLevel.LOW
    findings: list[LayerFinding] = Field(default_factory=list)
    matched_trusted_name: str | None = None
    variants: list[VariantRow] = Field(default_factory=list)


#: Friendly labels for rule names, used by the admin dashboard and mirrored
#: by the extension's hover card (rule names stay stable API identifiers).
RULE_LABELS: dict[str, str] = {
    "punycode_domain": "Punycode decoding (L1)",
    "normalization_altered": "Normalization change (L1)",
    "invisible_character": "Invisible character (L1)",
    "mixed_scripts": "Script mixing (L2)",
    "confusable_characters": "Confusable mapping (L3)",
    "trusted_name_skeleton_match": "Watchlist skeleton match (L3)",
}


def rule_label(rule: str) -> str:
    """Return a human-readable label for a fired rule name."""
    if rule in RULE_LABELS:
        return RULE_LABELS[rule]
    if rule.startswith("user_rule_"):
        return f"User rule {rule.removeprefix('user_rule_')} (L4)"
    return rule


class AnalyzeRequest(BaseModel):
    """Batch request accepted by the REST API and the CLI batch command."""

    texts: list[str] = Field(min_length=1)


class AnalyzeBatchResponse(BaseModel):
    """Batch response wrapper; keeps results aligned with request order."""

    results: list[AnalysisResult]


class ReviewRequest(BaseModel):
    """Manual LLM review request from the extension card or admin panel.

    The pipeline re-runs server-side on ``text``, so the prompt always
    contains fresh findings; the context fields only frame the situation.
    """

    text: str = Field(min_length=1, max_length=500)
    page_url: str = Field(default="", max_length=200)
    page_title: str = Field(default="", max_length=200)
    page_kind: str = Field(default="", max_length=40)  # link-target | visible-url | username
    context_snippet: str = Field(default="", max_length=300)


class ReviewResponse(BaseModel):
    """Binary LLM verdict plus a short explanation (<= 3 lines)."""

    dangerous: bool
    explanation: str
    model: str
    configured: bool = True
