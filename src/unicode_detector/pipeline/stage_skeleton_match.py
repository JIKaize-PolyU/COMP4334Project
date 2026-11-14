"""L3 -- Confusable skeleton and trusted-name matching stage.

Builds the input's UTS #39-style skeleton (every confusable character
replaced by its preferred target) and compares it against the watchlist
skeleton index. If the raw string differs from a trusted name but the
skeletons are identical, that is strong evidence of a homoglyph spoof.
"""

from __future__ import annotations

from unicode_detector.core.models import LayerFinding
from unicode_detector.pipeline.base import PipelineContext

LAYER = "skeleton_match"


class SkeletonMatchStage:
    """Stage L3: match the input skeleton against trusted names."""

    name = LAYER

    def run(self, ctx: PipelineContext) -> None:
        skeleton = ctx.unicode_data.skeleton(ctx.normalized)
        ctx.skeleton = skeleton

        # Record which characters were remapped; these are the visually
        # suspicious code points shown to the user.
        suspicious = ctx.unicode_data.remapped_positions(ctx.normalized)
        if suspicious:
            chars = ", ".join(
                f"{ctx.char_infos[i].code_point} ({ctx.char_infos[i].name})"
                for i in suspicious
                if i < len(ctx.char_infos)
            )
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule="confusable_characters",
                    positions=suspicious,
                    evidence=f"Characters with known look-alikes: {chars}.",
                )
            )

        if ctx.watchlist is None:
            return
        trusted = ctx.watchlist.match_skeleton(skeleton)
        # A genuine name with different capitalization is still genuine.
        if trusted == ctx.normalized:
            return

        raw_source = ctx.analysis_source or ctx.original
        raw_match = False
        if trusted is None and raw_source != ctx.normalized:
            raw_skeleton = ctx.unicode_data.skeleton(raw_source)
            trusted = ctx.watchlist.match_skeleton(raw_skeleton)
            if trusted is not None and trusted != ctx.normalized:
                skeleton = raw_skeleton
                ctx.skeleton = raw_skeleton
                raw_match = True
        if trusted is None or trusted == ctx.normalized:
            return

        ctx.matched_trusted_name = trusted
        ctx.findings.append(
            LayerFinding(
                layer=LAYER,
                rule="trusted_name_skeleton_match",
                # Raw and normalized offsets can differ. Describe raw
                # evidence explicitly instead of marking the wrong glyph.
                positions=[] if raw_match else suspicious,
                evidence=(
                    f"Skeleton '{skeleton}' is identical to trusted name "
                    f"'{trusted}', but the strings differ -- strong "
                    f"homoglyph spoofing evidence."
                    + (f" Matched before normalization: {raw_source!r}; "
                       + ", ".join(f"U+{ord(c):04X}" for c in raw_source if not c.isascii())
                       if raw_match else "")
                ),
            )
        )
