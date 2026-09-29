"""L4 -- User regex rule stage.

Evaluates the user-defined regex rules managed through the admin page or
CLI. These rules form a blocklist for *known-malicious literal addresses* --
threats with no look-alike characters that the homoglyph layers cannot see
(e.g. a lure domain like ``aattacker.com`` that victims are told to copy
into the address bar).

Because such lures are often posted with spacing obfuscation
(``a a t t a c k e r . c o m``) to evade naive filters, each rule is
evaluated twice: on the normalized text and on a whitespace-stripped copy.
Positions from a stripped-copy hit are mapped back to the original string
offsets so the UI still highlights the right characters.

A fired rule is treated as strong evidence because users register rules for
threats they care about explicitly.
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

        # Second pass on a whitespace-stripped copy to catch lures posted
        # with spacing obfuscation ("a a t t a c k e r . c o m").
        compact, index_map = _strip_whitespace(ctx.normalized)
        if compact == ctx.normalized:
            return
        for match in ctx.rule_store.find_matches(compact):
            positions = sorted({index_map[i] for i in match.positions})
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule=f"user_rule_{match.rule.id}",
                    positions=positions,
                    evidence=(
                        "User rule matched after removing spacing obfuscation: "
                        f"{match.rule.description or match.rule.pattern}"
                    ),
                )
            )


def _strip_whitespace(text: str) -> tuple[str, list[int]]:
    """Remove whitespace; return the compact string plus index mapping."""
    index_map = [i for i, char in enumerate(text) if not char.isspace()]
    compact = "".join(char for char in text if not char.isspace())
    return compact, index_map
