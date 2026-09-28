"""L6 -- Risk aggregation stage.

Combines all prior findings into a single LOW / MEDIUM / HIGH verdict
using a small, explainable rule set (a course-project heuristic, not a
deployed model):

- HIGH: a trusted-name skeleton match, a user regex rule hit, or a
  classifier verdict -- direct evidence of impersonation.
- MEDIUM: mixed scripts, invisible characters, or normalization changes --
  worth inspecting, not conclusive.
- LOW: everything else.

Note: the ``confusable_characters`` finding is intentionally informational
and does not escalate risk on its own. Nearly every non-ASCII character
has a known look-alike (accented Latin words, CJK text), so escalating on
mere presence would flood normal multilingual text with false alarms.
Escalation requires corroborating structure (script mixing, invisibles)
or a trusted-name match.
"""

from __future__ import annotations

from unicode_detector.core.models import RISK_ORDER, RiskLevel
from unicode_detector.pipeline.base import PipelineContext

LAYER = "risk"

#: Findings whose rules imply each risk level (highest match wins).
_HIGH_RULES = frozenset({"trusted_name_skeleton_match", "bert_malicious"})
_MEDIUM_RULES = frozenset(
    {"mixed_scripts", "invisible_character", "normalization_altered"}
)


class RiskAggregationStage:
    """Stage L6: aggregate findings into the final risk verdict."""

    name = LAYER

    def run(self, ctx: PipelineContext) -> None:
        verdict = RiskLevel.LOW
        for finding in ctx.findings:
            if finding.rule in _HIGH_RULES or finding.layer == "regex_rule":
                verdict = _raise(verdict, RiskLevel.HIGH)
            elif finding.rule in _MEDIUM_RULES:
                verdict = _raise(verdict, RiskLevel.MEDIUM)
        ctx.risk = verdict


def _raise(current: RiskLevel, candidate: RiskLevel) -> RiskLevel:
    """Return the more severe of two verdicts."""
    if RISK_ORDER[candidate] > RISK_ORDER[current]:
        return candidate
    return current
