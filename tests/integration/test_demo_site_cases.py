"""Demo-site case verification: every variant on the demo pages, checked.

Parses the actual demo HTML files, extracts the same candidates the
extension's collector would (link targets canonicalized to punycode the
way Chrome does, visible URLs incl. leaf elements, usernames), runs each
through the real pipeline, and asserts the expected verdict.

Expectations are hardcoded per demo string so this test encodes the demo
script's claims; if the demo pages change, update EXPECTED accordingly.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import pytest

from unicode_detector.core.models import RiskLevel

DEMO_DIR = Path(__file__).resolve().parents[2] / "examples" / "demo_site"
BASE_URL = "http://127.0.0.1:8080/"

URL_LIKE = re.compile(
    r"^(https?://|www\.)|\b[\w-]+\.(com|net|org|io|edu|gov|hk|example|app|dev|me|tv|us)\b",
    re.IGNORECASE,
)
USERNAME_CLASS = re.compile(r"username|user-name|user_name|author|handle", re.IGNORECASE)
TEXT_TAGS = {"span", "p", "li", "td", "h1", "h2", "h3", "h4", "h5", "h6"}


class CollectorMirror(HTMLParser):
    """Mirrors collector.js extraction logic for static HTML files."""

    def __init__(self, page_url: str) -> None:
        super().__init__()
        self.page_url = page_url
        self.items: list[tuple[str, str]] = []  # (kind, text)
        self._seen: set[str] = set()
        self._stack: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = dict(attrs)
        self._stack.append({"tag": tag, "attrs": attr, "children": 0, "text": ""})
        if len(self._stack) > 1:
            self._stack[-2]["children"] += 1
        if tag == "a" and attr.get("href"):
            href = urljoin(self.page_url, attr["href"])
            # Canonicalize now (as Chrome does) so the Unicode visible text
            # of the same anchor is not wrongly deduped against the href.
            self._emit("link-target", chrome_canonicalize(href))

    def handle_data(self, data: str) -> None:
        for frame in self._stack:
            frame["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if not self._stack:
            return
        frame = self._stack.pop()
        text = frame["text"].strip()
        if frame["tag"] == "a" and text:
            self._emit("visible-url", text, url_like_only=True)
        elif frame["tag"] in TEXT_TAGS and frame["children"] == 0 and text:
            inside_anchor = any(f["tag"] == "a" for f in self._stack)
            if not inside_anchor:
                self._emit("visible-url", text, url_like_only=True, max_len=100)
        classes = frame["attrs"].get("class", "")
        if USERNAME_CLASS.search(classes) and text:
            self._emit("username", text, max_len=64)

    def _emit(self, kind: str, text: str, url_like_only: bool = False, max_len: int = 0) -> None:
        if max_len and len(text) > max_len:
            return
        if url_like_only and not URL_LIKE.search(text):
            return
        if text and text not in self._seen:
            self._seen.add(text)
            self.items.append((kind, text))


def chrome_canonicalize(text: str) -> str:
    """Reproduce Chrome's href canonicalization: Unicode host -> A-labels."""
    if "://" not in text:
        return text
    parts = urlsplit(text)
    host = parts.netloc
    if not host or all(ord(c) < 128 for c in host):
        return text
    try:
        a_label = host.encode("idna").decode("ascii")
    except UnicodeError:
        return text
    return text.replace(host, a_label, 1)


def collect_demo_texts() -> dict[str, list[tuple[str, str]]]:
    """Extract candidates from each demo page; hrefs are A-label encoded."""
    pages: dict[str, list[tuple[str, str]]] = {}
    for page in ("index.html", "spoofed.html", "email.html"):
        parser = CollectorMirror(BASE_URL + page)
        parser.feed((DEMO_DIR / page).read_text(encoding="utf-8"))
        pages[page] = list(parser.items)
    return pages


PAGES = collect_demo_texts()

# Expected risk verdict per exact candidate text (A-labels for link targets).
CY_A, CY_O, CY_E = "а", "о", "е"  # Cyrillic homoglyphs used by the demo
GR_O = "ο"  # Greek omicron


def _alabel(host: str) -> str:
    return host.encode("idna").decode("ascii")


EXPECTED: dict[str, dict[str, RiskLevel]] = {
    "spoofed.html": {
        f"https://{_alabel(f'p{CY_A}yp{CY_A}l.com')}/login": RiskLevel.HIGH,
        f"https://p{CY_A}yp{CY_A}l.com/login": RiskLevel.HIGH,
        f"https://{_alabel(f'g{GR_O}{GR_O}gle.com')}/security": RiskLevel.HIGH,
        f"https://g{GR_O}{GR_O}gle.com/security": RiskLevel.HIGH,
        # Documented blind spot: multi-char "rn" imitating "m" (see
        # docs/ARCHITECTURE.md); the guide page presents it as such.
        "https://rnicrosoft.com/reset": RiskLevel.LOW,
        f"https://{_alabel(f'{CY_A}mazon.com')}/signin": RiskLevel.HIGH,
        f"https://{CY_A}mazon.com/signin": RiskLevel.HIGH,
        f"https://{_alabel(f'{CY_O}ctobank.example')}/verify": RiskLevel.HIGH,
        f"https://{CY_O}ctobank.example/verify": RiskLevel.HIGH,
        f"{CY_O}ctobank.example": RiskLevel.HIGH,  # spoofed brand header
        f"support_{CY_O}ctobank": RiskLevel.MEDIUM,  # staff impersonation handle
        "admin": RiskLevel.LOW,
        # Mixed scripts without a watchlist target: MEDIUM (L2 only).
        f"https://secure-раyment.example/pay": RiskLevel.MEDIUM,
        f"https://{_alabel('secure-раyment.example')}/pay": RiskLevel.MEDIUM,
        # Invisible zero-width space in a handle: MEDIUM (L1).
        "ad​min": RiskLevel.MEDIUM,
        # Blocklist lures: no homoglyphs, caught by user regex rules (L4).
        "https://free-gift-claim.com/claim": RiskLevel.HIGH,
        "https://wallet-airdrop.io/": RiskLevel.HIGH,
        "https://aattacker.com/": RiskLevel.HIGH,
    },
    "index.html": {
        "https://octobank.example/accounts": RiskLevel.LOW,
        "https://octobank.example/cards": RiskLevel.LOW,
        "https://mailnest.example": RiskLevel.LOW,
        "octobank.example": RiskLevel.LOW,  # legitimate brand header
        "café_lover": RiskLevel.LOW,
        "张伟": RiskLevel.LOW,
        "support_octobank": RiskLevel.LOW,
    },
    "email.html": {
        # Default embedded variant of the phishing email demo.
        f"https://{_alabel(f'p{CY_A}yp{CY_A}l.com')}/login": RiskLevel.HIGH,
        f"https://p{CY_A}yp{CY_A}l.com/login": RiskLevel.HIGH,
    },
}


def _all_expected_texts() -> list[tuple[str, str, RiskLevel]]:
    cases = []
    for page, mapping in EXPECTED.items():
        for text, risk in mapping.items():
            cases.append((page, text, risk))
    return cases


@pytest.mark.parametrize("page,text,expected", _all_expected_texts())
def test_demo_case_verdict(pipeline, page: str, text: str, expected: RiskLevel) -> None:
    """Each demo candidate must get exactly the verdict the demo claims."""
    extracted = {t for _, t in PAGES[page]}
    assert text in extracted, f"collector mirror did not extract {text!r} from {page}"
    result = pipeline.analyze(text)
    assert result.risk == expected, (
        f"{text!r}: expected {expected.value}, got {result.risk.value} "
        f"(findings: {[f.rule for f in result.findings]})"
    )


def test_extraction_covers_every_expected_case() -> None:
    """Sanity: the mirror found candidates on every demo page."""
    for page in ("index.html", "spoofed.html", "email.html"):
        assert PAGES[page], f"no candidates extracted from {page}"


def test_localhost_nav_links_stay_low(pipeline) -> None:
    """Navigation links between demo pages must never be flagged."""
    for page, items in PAGES.items():
        for kind, text in items:
            if text.startswith(BASE_URL):
                assert pipeline.analyze(text).risk == RiskLevel.LOW
