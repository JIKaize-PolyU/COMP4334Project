"""Regression tests for the L1 normalization stage.

Covers the two bugs found during end-to-end verification:
1. Full URLs must not trigger ``normalization_altered`` merely because the
   host was extracted for analysis (every URL would otherwise be MEDIUM).
2. The ``punycode_domain`` finding must fire only when an actual A-label
   (``xn--``) was decoded.
"""

from unicode_detector.core.models import RiskLevel

CYRILLIC_A = "а"


def test_benign_url_is_low_risk(pipeline) -> None:
    result = pipeline.analyze("https://octobank.example/accounts")
    assert result.risk == RiskLevel.LOW
    assert result.findings == []


def test_punycode_finding_only_for_alabels(pipeline) -> None:
    plain = pipeline.analyze("https://octobank.example/accounts")
    assert not any(f.rule == "punycode_domain" for f in plain.findings)

    a_label = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com".encode("idna").decode("ascii")
    spoof = pipeline.analyze(f"https://{a_label}/login")
    assert any(f.rule == "punycode_domain" for f in spoof.findings)
    assert spoof.risk == RiskLevel.HIGH


def test_bare_domain_unchanged_is_low_risk(pipeline) -> None:
    assert pipeline.analyze("octobank.example").risk == RiskLevel.LOW
