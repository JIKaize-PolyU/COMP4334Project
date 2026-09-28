"""Local adapter running a transformers text-classification model.

``transformers`` and a backend (PyTorch) are optional dependencies; they
are imported lazily so the base installation stays lightweight. The model
is loaded once and reused. Any import or inference failure fails open.
"""

from __future__ import annotations

import logging

from unicode_detector.core.models import LayerFinding

logger = logging.getLogger(__name__)


class LocalBertClassifier:
    """Runs a local Hugging Face classifier as the final pipeline layer."""

    def __init__(self, model_name: str, threshold: float) -> None:
        self._model_name = model_name
        self._threshold = threshold
        self._pipeline = None  # lazy: only loaded on first use

    def _ensure_pipeline(self) -> None:
        if self._pipeline is not None:
            return
        from transformers import pipeline as hf_pipeline  # optional dependency

        self._pipeline = hf_pipeline("text-classification", model=self._model_name)

    def classify(self, text: str) -> LayerFinding | None:
        try:
            self._ensure_pipeline()
            outputs = self._pipeline(text, truncation=True)
        except Exception as exc:
            logger.warning("Local BERT inference failed (%s); failing open", exc)
            return None

        top = outputs[0] if outputs and isinstance(outputs[0], dict) else None
        if not top:
            return None
        label = str(top.get("label", "")).lower()
        score = float(top.get("score", 0.0))
        # Accept common malicious label spellings used by guard models.
        if label in {"malicious", "phishing", "positive", "label_1"} and score >= self._threshold:
            return LayerFinding(
                layer="bert",
                rule="bert_malicious",
                evidence=(
                    f"Local classifier '{self._model_name}' judged the text "
                    f"malicious with confidence {score:.2f}."
                ),
            )
        return None
