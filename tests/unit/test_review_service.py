"""Unit tests for ReviewService: parsing, capping, and failure paths.

All LLM calls are mocked; no real API traffic in tests.
"""

import pytest

from unicode_detector.core.models import ReviewRequest
from unicode_detector.review import service as review_module
from unicode_detector.review.service import ReviewService, ReviewUnavailable

CYRILLIC_A = "а"


def _service(pipeline, monkeypatch, reply: str) -> ReviewService:
    """ReviewService with a dummy key (parsing path) and a mocked client."""
    monkeypatch.setattr(
        review_module.OpenCodeGoClient,
        "complete_chat",
        lambda self, messages: reply,
    )
    settings = pipeline.settings.model_copy(update={"llm_api_key": "test-key"})
    return ReviewService(settings, pipeline)


def test_unconfigured_service_raises(pipeline) -> None:
    # The shared fixture has no key configured.
    service = ReviewService(pipeline.settings, pipeline)
    with pytest.raises(ReviewUnavailable):
        service.review(ReviewRequest(text="aattacker.com"))


def test_parses_fenced_json_and_caps_explanation(pipeline, monkeypatch) -> None:
    # Note: JSON string literals require escaped newlines (\\n).
    reply = (
        "```json\n"
        '{"dangerous": true, "explanation": "line1\\nline2\\nline3\\nline4"}\n'
        "```"
    )
    service = _service(pipeline, monkeypatch, reply)
    result = service.review(
        ReviewRequest(text=f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com")
    )
    assert result.dangerous is True
    assert result.explanation == "line1\nline2\nline3"  # capped at 3 lines
    assert result.model == pipeline.settings.llm_model


def test_parses_safe_verdict(pipeline, monkeypatch) -> None:
    service = _service(pipeline, monkeypatch, '{"dangerous": false, "explanation": "ok"}')
    result = service.review(ReviewRequest(text="café"))
    assert result.dangerous is False


def test_bad_json_raises_unavailable(pipeline, monkeypatch) -> None:
    service = _service(pipeline, monkeypatch, "not json at all")
    with pytest.raises(ReviewUnavailable):
        service.review(ReviewRequest(text="aattacker.com"))


def test_client_error_raises_unavailable(pipeline, monkeypatch) -> None:
    def _raise(self, messages):
        from unicode_detector.review.client import LLMError

        raise LLMError("boom")

    monkeypatch.setattr(review_module.OpenCodeGoClient, "complete_chat", _raise)
    settings = pipeline.settings.model_copy(update={"llm_api_key": "test-key"})
    service = ReviewService(settings, pipeline)
    with pytest.raises(ReviewUnavailable):
        service.review(ReviewRequest(text="aattacker.com"))
