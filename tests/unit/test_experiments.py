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
from unicode_detector.core.rules import RegexRuleStore

from experiments.datasets import generator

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
