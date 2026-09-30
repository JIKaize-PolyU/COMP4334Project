"""Unit tests for the experiment suite: datasets, baselines, and ablation.

Generators write to ``tmp_path`` only, so the tracked dataset files are
never touched by the test run.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from unicode_detector.core.config import PROJECT_ROOT
from unicode_detector.core.idna import decode_domain
from unicode_detector.core.models import RiskLevel
from unicode_detector.core.rules import RegexRuleStore

from experiments.datasets import generator
from experiments.evaluation.ablation import build_variant
from experiments.evaluation.runner import method_flags
from experiments.evaluation.variant_table import benign_family

TRACKED_CORE = PROJECT_ROOT / "experiments" / "datasets" / "homoglyph_dataset.csv"


def _read(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _content(path: Path) -> bytes:
    """File bytes with line endings normalized (git may rewrite CRLF)."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def test_core_dataset_regenerates_unchanged(tmp_path: Path) -> None:
    # The fixed seed must reproduce the tracked core dataset exactly.
    output = generator.generate_dataset(tmp_path / "core.csv")
    assert _content(output) == _content(TRACKED_CORE)


def test_stage_suite_is_deterministic(tmp_path: Path) -> None:
    first = generator.generate_stage_suite(tmp_path / "a.csv").read_bytes()
    second = generator.generate_stage_suite(tmp_path / "b.csv").read_bytes()
    assert first == second


def test_stage_suite_family_sizes(tmp_path: Path) -> None:
    rows = _read(generator.generate_stage_suite(tmp_path / "suite.csv"))
    sizes = Counter(row["attack_type"] or row["label"] for row in rows)
    assert sizes == {
        "invisible_insertion": generator.INVISIBLE_TARGET,
        "compatibility_form": generator.COMPAT_TARGET,
        "punycode_alabel": generator.PUNYCODE_TARGET,
        "blocklist_literal": generator.BLOCKLIST_LITERAL_TARGET,
        "blocklist_spaced": generator.BLOCKLIST_SPACED_TARGET,
        "benign": generator.CASE_PROBE_TARGET,
    }


def test_stage_suite_label_hygiene(tmp_path: Path) -> None:
    rows = _read(generator.generate_stage_suite(tmp_path / "suite.csv"))
    rule_store = RegexRuleStore(PROJECT_ROOT / "data" / "watchlist" / "regex_rules.json")
    rule_store.load()
    for row in rows:
        text, family, base = row["text"], row["attack_type"], row["base_name"]
        if family == "invisible_insertion":
            stripped = "".join(ch for ch in text if ch not in generator._INVISIBLE_CHARS)
            assert stripped == base and text != base
        elif family == "compatibility_form":
            assert text != base and generator._nfkc_fold(text) == base
        elif family == "punycode_alabel":
            assert text.isascii() and "xn--" in text
            assert decode_domain(text) is not None
        elif family.startswith("blocklist_"):
            assert rule_store.find_matches(text.replace(" ", ""))
        else:
            assert row["label"] == "benign" and text.isascii() and text != text.lower()


def test_method_flags_separate_raw_and_normalized_baselines(pipeline) -> None:
    # Punycode spoof: pure ASCII on the wire, Cyrillic once decoded.
    punycode = method_flags(pipeline.analyze("xn--pypl-53dc.com"))
    assert not punycode["A0_raw_non_ascii"]
    assert punycode["A1_normalized_non_ascii"]
    # Fullwidth spoof: non-ASCII on the wire, plain ASCII after NFKC.
    fullwidth = method_flags(pipeline.analyze("p\uff41ypal.com"))
    assert fullwidth["A0_raw_non_ascii"]
    assert not fullwidth["A1_normalized_non_ascii"]


def test_ablation_without_l1_misses_punycode(settings) -> None:
    full = build_variant(frozenset(), settings)
    no_l1 = build_variant(frozenset({"L1"}), settings)
    assert full.analyze("xn--pypl-53dc.com").risk == RiskLevel.HIGH
    assert no_l1.analyze("xn--pypl-53dc.com").risk == RiskLevel.LOW


def test_ablation_without_l4_misses_blocklist_lure(settings) -> None:
    full = build_variant(frozenset(), settings)
    no_l4 = build_variant(frozenset({"L4"}), settings)
    assert full.analyze("a a t t a c k e r . c o m").risk == RiskLevel.HIGH
    assert no_l4.analyze("a a t t a c k e r . c o m").risk == RiskLevel.LOW


def test_benign_family_grouping() -> None:
    assert benign_family("PayPal.com", ["Latin"]) == "benign_ascii_mixed_case"
    assert benign_family("my-harbor.example", ["Latin"]) == "benign_ascii"
    assert benign_family("\u30c8\u30e8\u30bf", ["Katakana"]) == "benign_japanese"
    assert benign_family("caf\u00e9.example", ["Latin"]) == "benign_accented_latin"
