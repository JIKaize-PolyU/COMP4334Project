"""Unit tests for the user regex rule store."""

import pytest

from unicode_detector.core.rules import RegexRuleStore


def test_add_and_match(tmp_path) -> None:
    store = RegexRuleStore(tmp_path / "rules.json")
    store.load()
    rule = store.add(r"\d{4}-\d{4}", "Looks like a partial card number")
    matches = store.find_matches("call 1234-5678 now")
    assert len(matches) == 1
    assert matches[0].rule.id == rule.id
    assert matches[0].positions == list(range(5, 14))


def test_invalid_pattern_rejected(tmp_path) -> None:
    store = RegexRuleStore(tmp_path / "rules.json")
    store.load()
    with pytest.raises(ValueError):
        store.add(r"(unclosed")


def test_disabled_rule_does_not_match(tmp_path) -> None:
    store = RegexRuleStore(tmp_path / "rules.json")
    store.load()
    rule = store.add(r"secret", "test rule")
    store.set_enabled(rule.id, False)
    assert store.find_matches("a secret string") == []


def test_persistence(tmp_path) -> None:
    path = tmp_path / "rules.json"
    store = RegexRuleStore(path)
    store.load()
    store.add(r"hello", "greeting")
    store2 = RegexRuleStore(path)
    store2.load()
    assert [r.pattern for r in store2.rules()] == [r"hello"]


def test_remove(tmp_path) -> None:
    store = RegexRuleStore(tmp_path / "rules.json")
    store.load()
    rule = store.add(r"abc")
    assert store.remove(rule.id) is True
    assert store.remove(rule.id) is False
