"""L4 -- User regex rule stage.

Evaluates the user-defined regex rules managed through the admin page or
CLI. A fired rule is treated as strong evidence because users register
rules for threats they care about explicitly.
"""

from __future__ import annotations

from unicode_detector.core.models import LayerFinding
from unicode_detector.pipeline.base import PipelineContext

LAYER = "regex_rule"


class RegexRuleStage:
    """Stage L4: apply user-defined regex rules to the normalized string."""

    name = LAYER

    def run(self, ctx: PipelineContext) -> None:
        if ctx.rule_store is None:
            return
        for match in ctx.rule_store.find_matches(ctx.normalized):
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule=f"user_rule_{match.rule.id}",
                    positions=match.positions,
                    evidence=(
                        f"User rule matched: {match.rule.description or match.rule.pattern}"
                    ),
                )
            )
