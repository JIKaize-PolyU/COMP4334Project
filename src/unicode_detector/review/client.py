"""OpenCode Go HTTP client (OpenAI-compatible chat completions).

Call pattern validated against a sibling project's production usage:
- POST {base_url}/chat/completions with an OpenAI messages payload
- A browser User-Agent header is required to pass the Cloudflare WAF
  (otherwise error 1010)
- A stable ``x-opencode-session`` header is required for routing
- HTTP 429 gets one backoff retry; JSON wrapped in markdown fences is
  stripped before parsing

The client never logs the API key or full prompts.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid

import httpx

logger = logging.getLogger(__name__)

#: Browser UA required by the OpenCode Go Cloudflare WAF.
_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

_RETRYABLE_STATUS = {429, 502, 503}


class LLMError(RuntimeError):
    """Raised when the LLM endpoint cannot produce a usable answer."""


class OpenCodeGoClient:
    """Minimal chat-completion client for OpenCode Go."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://opencode.ai/zen/go/v1",
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        # One stable session id per client instance (required for routing).
        self._session_id = uuid.uuid4().hex

    def complete_chat(self, messages: list[dict]) -> str:
        """Send a chat completion and return the assistant's text."""
        payload = {"model": self.model, "messages": messages, "stream": False}
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
            "User-Agent": _BROWSER_UA,
            "x-opencode-session": self._session_id,
        }

        last_error: Exception | None = None
        # One retry pass for rate limiting / transient gateway errors.
        for attempt in range(2):
            try:
                response = httpx.post(
                    f"{self._base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                    timeout=self._timeout,
                )
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(2)
                    continue
                break

            if response.status_code in _RETRYABLE_STATUS and attempt == 0:
                logger.warning("LLM endpoint status %d; backing off once", response.status_code)
                time.sleep(4)
                continue
            if response.status_code != 200:
                raise LLMError(
                    f"LLM endpoint returned {response.status_code}: "
                    f"{response.text[:300]}"
                )
            content = self._extract_content(response.json())
            if not content:
                raise LLMError("LLM endpoint returned an empty completion")
            return content

        raise LLMError(f"LLM request failed: {last_error}")

    @staticmethod
    def _extract_content(data: dict) -> str:
        """Pull the assistant text out of an OpenAI-compatible response."""
        choices = data.get("choices") or []
        if not choices:
            return ""
        message = choices[0].get("message") or {}
        content = message.get("content", "")
        if isinstance(content, str):
            return content
        if isinstance(content, list):  # block-style responses
            parts = [
                block.get("text") or block.get("content")
                for block in content
                if isinstance(block, dict)
            ]
            return "\n".join(part for part in parts if isinstance(part, str))
        return ""


def strip_markdown_fences(text: str) -> str:
    """Strip ```json fences or extract the first balanced JSON object."""
    stripped = text.strip()
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", stripped, re.DOTALL)
    if match and match.group(1).strip().startswith("{"):
        return match.group(1).strip()

    start = stripped.find("{")
    if start < 0:
        return stripped
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(stripped)):
        char = stripped[index]
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return stripped[start : index + 1]
    return stripped


def parse_verdict_json(text: str) -> dict:
    """Parse the model's reply as a verdict JSON object."""
    return json.loads(strip_markdown_fences(text))
