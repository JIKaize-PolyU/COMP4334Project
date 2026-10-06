"""Prompt construction for the manual LLM review.

The model receives the full flagged string, everything our detector found
about it (risk, impersonation target, per-character variants, fired
rules), and the page context it appeared in. It answers with a strict JSON
contract: a binary danger verdict plus an explanation of at most 3 lines.
"""

from __future__ import annotations

from unicode_detector.core.models import AnalysisResult, ReviewRequest, rule_label

SYSTEM_PROMPT = """You are a security reviewer embedded in a browser extension that detects \
Unicode homoglyph phishing and known-malicious lure addresses.

A rule-based detector has already flagged a string. Your job is to decide, \
using the surrounding web page context, whether this string is part of a \
genuine malicious lure (phishing, scam redirect, impersonation) or just \
ordinary text that happens to look unusual.

Rules:
- Answer with a JSON object only: {"dangerous": true|false, "explanation": "..."}
- The explanation must be at most 3 short lines, written for a non-expert.
- IMPORTANT: you are reviewing strings captured by a security detector, \
which may replay real attack content on local or demo pages. NEVER dismiss \
a string as safe merely because the page identifies itself as a demo, test, \
localhost, or educational exhibit. Judge what the string would do to a user \
who met it in the wild.
- Judge the *intent in context*: multilingual or accented text in legitimate \
content is not an attack by itself; a look-alike of a trusted brand inside \
a login, payment, or prize-claim context is a strong attack signal.
- Meta-text that merely *describes* attacks (annotations, badges, detector \
labels such as "Looks like", "caught by", "U+0430") is detector UI, not \
page content -- ignore it when judging intent.
- Do not invent facts beyond the evidence provided."""


def _format_variants(result: AnalysisResult) -> str:
    """Render the per-character variant table as compact prompt lines."""
    if not result.variants:
        return "  (no suspicious individual characters)"
    lines = []
    for row in result.variants:
        imitates = f" imitating {row.imitates}" if row.imitates else ""
        lines.append(
            f"  - position {row.position}: {row.char} ({row.code_point} "
            f"{row.unicode_name}){imitates}; caught by: "
            f"{', '.join(rule_label(r) for r in row.caught_by)}"
        )
    return "\n".join(lines)


def _format_findings(result: AnalysisResult) -> str:
    """Render fired rules as compact prompt lines."""
    if not result.findings:
        return "  (no detector findings)"
    return "\n".join(
        f"  - {rule_label(f.rule)}: {f.evidence}" for f in result.findings
    )


def build_review_messages(
    request: ReviewRequest, analysis: AnalysisResult
) -> list[dict]:
    """Build the chat-completions messages for one review request."""
    context_lines = []
    if request.page_url:
        context_lines.append(f"- Page URL: {request.page_url}")
    if request.page_title:
        context_lines.append(f"- Page title: {request.page_title}")
    if request.page_kind:
        context_lines.append(f"- String role on page: {request.page_kind}")
    if request.context_snippet:
        context_lines.append(f"- Surrounding text: {request.context_snippet}")
    context_block = "\n".join(context_lines) or "- (no page context provided)"

    user_prompt = f"""FLAGGED STRING (as shown to the user):
{request.text}

Normalized form: {analysis.normalized}
Detector risk verdict: {analysis.risk.value.upper()}
Impersonated trusted name: {analysis.matched_trusted_name or "(none)"}
Skeleton: {analysis.skeleton or "(none)"}
Scripts present: {", ".join(analysis.scripts) or "(none)"}

Detector findings:
{_format_findings(analysis)}

Suspicious characters:
{_format_variants(analysis)}

PAGE CONTEXT:
{context_block}

Decide whether this string functions as a malicious lure. If the page \
merely replays or displays captured attack content, judge the captured \
content, not the hosting harness. Return only the JSON object."""

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
