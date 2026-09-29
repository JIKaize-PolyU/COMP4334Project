"""End-to-end unit tests for the default detection pipeline."""

from unicode_detector.core.models import RiskLevel

CYRILLIC_A = "а"  # Cyrillic small letter a
CYRILLIC_E = "е"  # Cyrillic small letter ie
GREEK_OMICRON = "ο"  # Greek small letter omicron

SPOOF_PAYPAL = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"


def test_cyrillic_spoof_is_high_risk(pipeline) -> None:
    result = pipeline.analyze(SPOOF_PAYPAL)
    assert result.risk == RiskLevel.HIGH
    assert result.matched_trusted_name == "paypal.com"
    assert result.skeleton == "paypal.com"
    rules = {finding.rule for finding in result.findings}
    assert "trusted_name_skeleton_match" in rules
    assert "mixed_scripts" in rules
    # Only the two Cyrillic "a" characters deviate from the dominant Latin script.
    mixing = next(f for f in result.findings if f.rule == "mixed_scripts")
    assert mixing.positions == [1, 4]
    assert result.scripts == ["Cyrillic", "Latin"]


def test_legitimate_trusted_name_is_low_risk(pipeline) -> None:
    result = pipeline.analyze("paypal.com")
    assert result.risk == RiskLevel.LOW
    assert result.matched_trusted_name is None
    assert result.findings == []


def test_mixed_script_without_watchlist_match_is_medium(pipeline) -> None:
    # Mixed scripts but does not impersonate any trusted name.
    result = pipeline.analyze(f"zzq{CYRILLIC_A}zz9.example")
    assert result.risk == RiskLevel.MEDIUM
    rules = {finding.rule for finding in result.findings}
    assert "mixed_scripts" in rules
    assert "trusted_name_skeleton_match" not in rules


def test_greek_homoglyph_spoof_detected(pipeline) -> None:
    spoof = f"g{GREEK_OMICRON}{GREEK_OMICRON}gle.com"
    result = pipeline.analyze(spoof)
    assert result.risk == RiskLevel.HIGH
    assert result.matched_trusted_name == "google.com"


def test_invisible_character_flagged(pipeline) -> None:
    result = pipeline.analyze("pay​pal.com")  # contains zero-width space
    rules = {finding.rule for finding in result.findings}
    assert "invisible_character" in rules
    assert result.risk in {RiskLevel.MEDIUM, RiskLevel.HIGH}


def test_benign_multilingual_name_is_low_risk(pipeline) -> None:
    # A legitimate Han-script name must not be flagged by a naive filter.
    result = pipeline.analyze("北京大学")
    assert result.risk == RiskLevel.LOW
    assert result.findings == []


def test_benign_accented_latin_word_is_not_high(pipeline) -> None:
    result = pipeline.analyze("café")
    assert result.risk != RiskLevel.HIGH


def test_user_regex_rule_escalates_to_high(pipeline) -> None:
    # Add the rule through the pipeline's own store instance so the stage
    # sees it immediately (mirrors how the service manages rules).
    pipeline.rule_store.add(r"free[-_]?gift", "Giveaway scam phrase")
    result = pipeline.analyze("claim-your-free-gift.example")
    assert result.risk == RiskLevel.HIGH
    assert any(f.layer == "regex_rule" for f in result.findings)


def test_batch_preserves_order(pipeline) -> None:
    texts = ["paypal.com", SPOOF_PAYPAL, "北京大学"]
    results = pipeline.analyze_batch(texts)
    assert [r.text for r in results] == texts


def test_blocklist_rule_catches_spacing_obfuscation(pipeline) -> None:
    # The blocklist narrative: a known-bad literal address, plus its
    # "remove the spaces" chat-lure form, must both escalate to HIGH.
    pipeline.rule_store.add(r"aattacker\.com", "Known malicious lure domain")
    plain = pipeline.analyze("aattacker.com")
    obfuscated = pipeline.analyze("a a t t a c k e r . c o m")
    assert plain.risk == RiskLevel.HIGH
    assert obfuscated.risk == RiskLevel.HIGH
    assert any(f.layer == "regex_rule" for f in obfuscated.findings)
    # Mapped positions point at the original (spaced) string's characters.
    hit = next(f for f in obfuscated.findings if f.layer == "regex_rule")
    assert hit.positions and all(i < len("a a t t a c k e r . c o m") for i in hit.positions)
