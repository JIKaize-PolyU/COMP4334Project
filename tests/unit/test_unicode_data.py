"""Unit tests for UnicodeData: script lookup, skeletons, confusables."""

from unicode_detector.core.unicode_data import UnicodeData

CYRILLIC_A = "а"  # Cyrillic small letter a
CYRILLIC_O = "о"  # Cyrillic small letter o


def test_script_lookup_latin_and_cyrillic(unicode_data: UnicodeData) -> None:
    assert unicode_data.script_of("a") == "Latin"
    assert unicode_data.script_of(CYRILLIC_A) == "Cyrillic"
    assert unicode_data.script_of("1") == "Common"


def test_skeleton_maps_confusables(unicode_data: UnicodeData) -> None:
    spoof = "p" + CYRILLIC_A + "yp" + CYRILLIC_A + "l.com"
    assert unicode_data.skeleton(spoof) == "paypal.com"


def test_skeleton_stable_on_plain_ascii(unicode_data: UnicodeData) -> None:
    assert unicode_data.skeleton("paypal.com") == "paypal.com"


def test_remapped_positions(unicode_data: UnicodeData) -> None:
    spoof = "p" + CYRILLIC_A + "yp" + CYRILLIC_A + "l.com"
    assert unicode_data.remapped_positions(spoof) == [1, 4]


def test_distinct_scripts_ignores_neutral(unicode_data: UnicodeData) -> None:
    assert unicode_data.distinct_scripts("paypal.com") == ["Latin"]
    mixed = "p" + CYRILLIC_A + "ypal.com"
    assert unicode_data.distinct_scripts(mixed) == ["Cyrillic", "Latin"]
