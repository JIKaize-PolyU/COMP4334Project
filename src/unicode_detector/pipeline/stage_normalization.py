"""L1 -- Normalization stage.

Applies Unicode case folding and NFKC normalization so downstream stages
compare canonical forms, while the original string is preserved for
explanations. Also flags invisible and space-like characters (zero-width
joiners, bidi overrides, no-break spaces) that are invisible to the victim
but change the underlying string.
"""

from __future__ import annotations

import unicodedata

from unicode_detector.core.char_info import describe_characters
from unicode_detector.core.idna import decode_domain
from unicode_detector.core.models import LayerFinding
from unicode_detector.pipeline.base import PipelineContext

LAYER = "normalization"


class NormalizationStage:
    """Stage L1: canonicalize input and surface invisible characters."""

    name = LAYER

    def run(self, ctx: PipelineContext) -> None:
        # Browsers canonicalize Unicode domains to punycode; decode first so
        # analysis sees what the victim saw. Non-domain inputs pass through.
        decoded_domain = decode_domain(ctx.original)
        source = decoded_domain if decoded_domain is not None else ctx.original
        ctx.analysis_source = source

        normalized = unicodedata.normalize("NFKC", source.casefold())
        ctx.normalized = normalized
        ctx.char_infos = describe_characters(normalized, ctx.unicode_data.script_of)

        # Report only genuine punycode (A-label) decoding, not the routine
        # scheme/path stripping applied to every URL.
        if decoded_domain is not None and "xn--" in ctx.original.lower():
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule="punycode_domain",
                    evidence=(
                        f"Domain was punycode-encoded; victim sees "
                        f"'{decoded_domain}' instead of the raw A-label."
                    ),
                )
            )

        # Compare against the analysis source (decoded domain or original
        # text), not the raw input: extracting the host from a URL is not a
        # normalization change and must never count as one.
        # Letter case alone is not evidence of impersonation. Check NFKC
        # before and after folding so compatibility forms remain visible.
        if (unicodedata.normalize("NFKC", source) != source
                or normalized != source.casefold()):
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule="normalization_altered",
                    evidence=(
                        "Unicode compatibility normalization changed the string; visually identical "
                        "text may use non-canonical code points."
                    ),
                )
            )

        invisible = [info for info in ctx.char_infos if info.is_invisible]
        for info in invisible:
            ctx.findings.append(
                LayerFinding(
                    layer=LAYER,
                    rule="invisible_character",
                    positions=[info.index],
                    evidence=(
                        f"Character {info.code_point} ({info.name}, category "
                        f"{info.category}) is invisible or space-like when rendered."
                    ),
                )
            )
