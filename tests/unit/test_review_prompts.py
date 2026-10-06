"""Contract tests for the LLM review prompt construction."""

from unicode_detector.core.models import ReviewRequest
from unicode_detector.review.prompts import SYSTEM_PROMPT, build_review_messages

CYRILLIC_A = "а"


def test_prompt_contains_string_findings_variants_and_context(pipeline) -> None:
    text = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"
    analysis = pipeline.analyze(text)
    request = ReviewRequest(
        text=text,
        page_url="http://127.0.0.1:8080/spoofed.html",
        page_title="Attack catalog",
        page_kind="link-target",
        context_snippet="Urgent: verify your account",
    )
    messages = build_review_messages(request, analysis)

    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    user_prompt = messages[1]["content"]

    # The full string, detector evidence, and page context are all present.
    assert text in user_prompt
    assert "paypal.com" in user_prompt  # impersonation target
    assert "HIGH" in user_prompt  # detector verdict
    assert "U+0430" in user_prompt  # variant detail
    assert "Watchlist skeleton match" in user_prompt
    assert "http://127.0.0.1:8080/spoofed.html" in user_prompt
    assert "Attack catalog" in user_prompt
    assert "link-target" in user_prompt
    assert "Urgent: verify your account" in user_prompt


def test_system_prompt_enforces_binary_json_and_short_explanation() -> None:
    assert '"dangerous"' in SYSTEM_PROMPT
    assert "true|false" in SYSTEM_PROMPT
    assert "at most 3" in SYSTEM_PROMPT
    assert "JSON object only" in SYSTEM_PROMPT


def test_system_prompt_resists_demo_page_bias() -> None:
    # Regression for the observed failure: the model must not dismiss a
    # string as safe merely because the page is a demo/localhost replay.
    assert "NEVER dismiss" in SYSTEM_PROMPT
    assert "localhost" in SYSTEM_PROMPT
    assert "detector UI" in SYSTEM_PROMPT


def test_prompt_works_without_context(pipeline) -> None:
    request = ReviewRequest(text="aattacker.com")
    analysis = pipeline.analyze("aattacker.com")
    messages = build_review_messages(request, analysis)
    assert "no page context provided" in messages[1]["content"]
    assert "aattacker.com" in messages[1]["content"]
