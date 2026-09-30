"""Manual LLM review endpoint.

Invoked only by an explicit user action (the extension card's "Ask LLM"
button or the admin panel). The API key lives server-side and is never
exposed to the browser extension.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request

from unicode_detector.core.models import ReviewRequest, ReviewResponse
from unicode_detector.review.service import ReviewUnavailable

logger = logging.getLogger(__name__)

router = APIRouter(tags=["llm-review"])


@router.post("/llm-review", response_model=ReviewResponse)
def llm_review(payload: ReviewRequest, request: Request) -> ReviewResponse:
    """Run one manual LLM review of a flagged string in page context."""
    review_service = request.app.state.review_service
    try:
        return review_service.review(payload)
    except ReviewUnavailable as exc:
        logger.info("LLM review unavailable: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
