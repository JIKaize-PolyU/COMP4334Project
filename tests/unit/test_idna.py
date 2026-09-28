"""Unit tests for IDNA decoding and its pipeline integration."""

from unicode_detector.core.idna import decode_domain
from unicode_detector.core.models import RiskLevel

CYRILLIC_A = "а"


def test_decode_punycode_host() -> None:
    # Generate the A-label dynamically so the test never hardcodes punycode.
    u_label = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"
    a_label = u_label.encode("idna").decode("ascii")
    assert a_label.startswith("xn--")
    assert decode_domain(f"https://{a_label}/login") == u_label


def test_passthrough_plain_domain() -> None:
    assert decode_domain("paypal.com") == "paypal.com"


def test_non_domain_inputs_return_none() -> None:
    assert decode_domain("hello world") is None
    assert decode_domain("zhang_wei88") is None
    assert decode_domain("") is None


def test_pipeline_flags_punycode_spoof(pipeline) -> None:
    u_label = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"
    a_label = u_label.encode("idna").decode("ascii")
    result = pipeline.analyze(f"https://{a_label}/login")
    assert result.risk == RiskLevel.HIGH
    assert result.matched_trusted_name == "paypal.com"
    assert any(f.rule == "punycode_domain" for f in result.findings)
