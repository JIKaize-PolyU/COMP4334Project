"""Unit tests for per-character metadata helpers."""

from unicode_detector.core.char_info import describe_characters


def test_describe_basic_ascii(unicode_data) -> None:
    infos = describe_characters("ab", unicode_data.script_of)
    assert [info.code_point for info in infos] == ["U+0061", "U+0062"]
    assert all(info.is_ascii for info in infos)
    assert infos[0].name == "LATIN SMALL LETTER A"
    assert not any(info.is_invisible for info in infos)


def test_zero_width_space_flagged_invisible(unicode_data) -> None:
    infos = describe_characters("a​b", unicode_data.script_of)
    assert infos[1].is_invisible
    assert infos[1].code_point == "U+200B"


def test_no_break_space_flagged_invisible(unicode_data) -> None:
    infos = describe_characters("a b", unicode_data.script_of)
    assert infos[1].is_invisible


def test_plain_space_not_flagged(unicode_data) -> None:
    infos = describe_characters("a b", unicode_data.script_of)
    assert not infos[1].is_invisible
