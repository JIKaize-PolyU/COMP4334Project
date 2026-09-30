"""Analysis and health endpoints.

The browser extension's service worker posts page texts here; the admin
dashboard's quick-test box uses the same endpoint.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from unicode_detector.core.models import (
    AnalysisResult,
    AnalyzeBatchResponse,
    AnalyzeRequest,
)

router = APIRouter(tags=["analysis"])


@router.post("/analyze", response_model=AnalyzeBatchResponse)
def analyze(payload: AnalyzeRequest, request: Request) -> AnalyzeBatchResponse:
    """Analyze a batch of strings, preserving request order."""
    pipeline = request.app.state.pipeline
    results: list[AnalysisResult] = pipeline.analyze_batch(payload.texts)
    return AnalyzeBatchResponse(results=results)


@router.get("/health")
def health(request: Request) -> dict:
    """Liveness probe plus the summary shown on the admin dashboard."""
    app = request.app
    pipeline = app.state.pipeline
    return {
        "status": "ok",
        "unicode_version": pipeline.settings.unicode_version(),
        "pipeline_stages": pipeline.stage_names,
        "watchlist_size": len(pipeline.watchlist.entries()),
        "rule_count": len(pipeline.rule_store.rules()),
        "llm_configured": pipeline.settings.llm_configured,
        "llm_model": pipeline.settings.llm_model,
    }
