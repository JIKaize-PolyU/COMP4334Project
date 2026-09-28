"""HTTP adapter for a remote open-source guard BERT API.

Expected endpoint contract: ``POST {endpoint}`` with JSON body
``{"text": "..."}``, responding ``{"label": "malicious"|"benign",
"score": 0.0-1.0}``. Timeouts and malformed responses fail open (return
``None``) so a dead endpoint never blocks the pipeline.
"""

from __future__ import annotations

import logging

import httpx

from unicode_detector.core.models import LayerFinding

logger = logging.getLogger(__name__)


class HttpBertClassifier:
    """Calls a remote classifier endpoint as the final pipeline layer."""

    def __init__(self, endpoint: str, timeout_seconds: float, threshold: float) -> None:
        self._endpoint = endpoint
        self._timeout = timeout_seconds
        self._threshold = threshold

    def classify(self, text: str) -> LayerFinding | None:
        try:
            response = httpx.post(
                self._endpoint, json={"text": text}, timeout=self._timeout
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("BERT endpoint unavailable (%s); failing open", exc)
            return None

        label = str(payload.get("label", "")).lower()
        score = float(payload.get("score", 0.0))
        if label == "malicious" and score >= self._threshold:
            return LayerFinding(
                layer="bert",
                rule="bert_malicious",
                evidence=(
                    f"Remote classifier ({self._endpoint}) judged the text "
                    f"malicious with confidence {score:.2f}."
                ),
            )
        return None
