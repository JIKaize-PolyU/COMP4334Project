"""L2 -- Script-mixing stage.

Identifies the Unicode Script of every character and flags abnormal
combinations such as Latin mixed with Cyrillic -- the classic homoglyph
pattern. Characters with the neutral scripts Common/Inherited (digits,
punctuation, combining marks) never count as a distinct language script,
per UTS #39 guidance.
"""

from __future__ import annotations

from collections import Counter

from unicode_detector.core.models import LayerFinding
from unicode_detector.core.unicode_data import NEUTRAL_SCRIPTS
from unicode_detector.pipeline.base import PipelineContext

LAYER = "script_mixing"


class ScriptMixingStage:
    """Stage L2: flag strings that mix characters from multiple scripts."""

    name = LAYER

    def run(self, ctx: PipelineContext) -> None:
        text = ctx.normalized
        scripts = ctx.unicode_data.distinct_scripts(text)
        ctx.scripts = scripts
        if len(scripts) <= 1:
            return

        # Dominant script by character count (neutral scripts excluded) so
        # only genuinely out-of-place characters are highlighted.
        per_char = [
            info.script
            for info in ctx.char_infos
            if info.script not in NEUTRAL_SCRIPTS and info.script != "Unknown"
        ]
        dominant = Counter(per_char).most_common(1)[0][0]
        positions = [
            info.index
            for info in ctx.char_infos
            if info.script not in NEUTRAL_SCRIPTS and info.script != dominant
        ]
        ctx.findings.append(
            LayerFinding(
                layer=LAYER,
                rule="mixed_scripts",
                positions=positions,
                evidence=(
                    f"String mixes scripts {', '.join(scripts)}; "
                    f"{len(positions)} character(s) deviate from the dominant "
                    f"script {dominant}."
                ),
            )
        )
