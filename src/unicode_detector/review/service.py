"""Orchestration for the manual LLM review.

Flow: re-run the detection pipeline on the flagged string (so the prompt
carries fresh, accurate findings) -> build the prompt -> call OpenCode Go
-> parse the strict JSON verdict -> cap the explanation at 3 lines.
"""

from __future__ import annotations

import logging
from json import JSONDecodeError

from unicode_detector.core.config import Settings
from unicode_detector.core.models import ReviewRequest, ReviewResponse
from unicode_detector.pipeline.base import DetectionPipeline
from unicode_detector.review.client import LLMError, OpenCodeGoClient, parse_verdict_json
from unicode_detector.review.prompts import build_review_messages

logger = logging.getLogger(__name__)

_MAX_EXPLANATION_LINES = 3


class ReviewUnavailable(RuntimeError):
    """Raised when the LLM review cannot run (e.g. no API key configured)."""


class ReviewService:
    """Runs one manual review per request; fully synchronous and cheap."""

    def __init__(self, settings: Settings, pipeline: DetectionPipeline) -> None:
        self._settings = settings
        self._pipeline = pipeline

    @property
    def configured(self) -> bool:
        return self._settings.llm_configured

    def review(self, request: ReviewRequest) -> ReviewResponse:
        """Return the LLM verdict for a flagged string in page context."""
        if not self.configured:
            raise ReviewUnavailable(
                "LLM review is not configured; set UD_LLM_API_KEY in .env"
            )

        analysis = self._pipeline.analyze(request.text)
        messages = build_review_messages(request, analysis)

        client = OpenCodeGoClient(
            api_key=self._settings.llm_api_key,
            model=self._settings.llm_model,
            base_url=self._settings.llm_base_url,
            timeout_seconds=self._settings.llm_timeout_seconds,
        )
        try:
            raw = client.complete_chat(messages)
            payload = parse_verdict_json(raw)
        except (LLMError, JSONDecodeError) as exc:
            logger.warning("LLM review failed: %s", exc)
            raise ReviewUnavailable(f"LLM review failed: {exc}") from exc

        explanation = str(payload.get("explanation", "")).strip()
        explanation = "\n".join(explanation.splitlines()[:_MAX_EXPLANATION_LINES])
        return ReviewResponse(
            dangerous=bool(payload.get("dangerous")),
            explanation=explanation,
            model=self._settings.llm_model,
        )
