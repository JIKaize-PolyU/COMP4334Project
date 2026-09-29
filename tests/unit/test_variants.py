"""Unit tests for the aggregated variant rows (presentation contract)."""

from unicode_detector.core.models import rule_label

CYRILLIC_A = "а"
SPOOF_PAYPAL = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"


def test_variants_aggregate_per_character(pipeline) -> None:
    result = pipeline.analyze(SPOOF_PAYPAL)
    assert [row.position for row in result.variants] == [1, 4]
    row = result.variants[0]
    assert row.char == CYRILLIC_A
    assert row.code_point == "U+0430"
    assert row.unicode_name == "CYRILLIC SMALL LETTER A"
    assert "U+0061" in row.imitates  # imitates Latin a
    # All three stages that flagged this character are listed.
    assert "mixed_scripts" in row.caught_by
    assert "confusable_characters" in row.caught_by
    assert "trusted_name_skeleton_match" in row.caught_by


def test_benign_input_has_no_variants(pipeline) -> None:
    assert pipeline.analyze("paypal.com").variants == []
    assert pipeline.analyze("北京大学").variants == []


def test_invisible_character_gets_row_without_imitates(pipeline) -> None:
    result = pipeline.analyze("pay​pal.com")  # zero-width space at index 3
    zwsp = next(row for row in result.variants if row.position == 3)
    assert zwsp.code_point == "U+200B"
    assert zwsp.imitates == ""
    assert "invisible_character" in zwsp.caught_by


def test_rule_labels() -> None:
    assert rule_label("mixed_scripts") == "Script mixing (L2)"
    assert rule_label("user_rule_7") == "User rule 7 (L4)"
    assert rule_label("unknown_rule") == "unknown_rule"
