"""Regression tests for the L1 normalization stage.

Covers the two bugs found during end-to-end verification:
1. Full URLs must not trigger ``normalization_altered`` merely because the
   host was extracted for analysis (every URL would otherwise be MEDIUM).
2. The ``punycode_domain`` finding must fire only when an actual A-label
   (``xn--``) was decoded.
"""

from unicode_detector.core.models import RiskLevel
import pytest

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


@pytest.mark.parametrize("text", ["Cloudflare.com", "GitHub.com", "ZephyrWillow", "PAYPAL.COM"])
def test_case_only_changes_do_not_raise_risk(pipeline, text) -> None:
    result = pipeline.analyze(text)
    assert result.risk == RiskLevel.LOW
    assert not any(f.rule == "normalization_altered" for f in result.findings)


def test_compatibility_normalization_still_warns(pipeline) -> None:
    result = pipeline.analyze("p\uff41ypal.com")
    assert result.risk == RiskLevel.MEDIUM
    assert any(f.rule == "normalization_altered" for f in result.findings)


@pytest.mark.parametrize("text,target", [("b\u0184c.com", "bbc.com"), ("\u0399ive.com", "live.com")])
def test_pre_normalization_skeleton_preserves_attack_evidence(pipeline, text, target) -> None:
    result = pipeline.analyze(text)
    assert result.risk == RiskLevel.HIGH
    assert result.matched_trusted_name == target
    finding = next(f for f in result.findings if f.rule == "trusted_name_skeleton_match")
    assert "before normalization" in finding.evidence
    assert "U+" in finding.evidence
    assert finding.positions == []  # raw offsets must not mark normalized text
