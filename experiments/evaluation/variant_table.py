"""Per-variant detection table: every attack family against every method.

For each attack family in the combined set (core dataset + stage-coverage
suite) this reports the fraction of samples each method flags: the
baselines A0/A1, the single-signal methods B/C, the full pipeline D, and
the four ablation variants of D. Benign samples are grouped into families
derived from their scripts, so the same columns read as false-positive
rates on the benign rows.

Output: ``experiments/results/variant_detection.csv``.
"""

from __future__ import annotations

import logging
from collections import defaultdict

from unicode_detector.core.models import AnalysisResult, RiskLevel
from unicode_detector.pipeline.factory import create_default_pipeline

from experiments.evaluation.ablation import VARIANTS, build_variant
from experiments.evaluation.runner import (
    DATASET_PATH,
    METHODS,
    RESULTS_DIR,
    STAGE_SUITE_PATH,
    load_dataset,
    method_flags,
    write_csv,
)

logger = logging.getLogger(__name__)

_FLAGGED = {RiskLevel.MEDIUM, RiskLevel.HIGH}

#: Attack family -> the stage(s) designed to intercept it (report grouping).
DESIGNED_STAGE: dict[str, str] = {
    "invisible_insertion": "L1",
    "compatibility_form": "L1",
    "punycode_alabel": "L1",
    "unmapped_cross_script": "L2",
    "latin_cyrillic": "L2+L3",
    "latin_greek": "L2+L3",
    "mixed_multi": "L2+L3",
    "same_script": "L1/L3",
    "blocklist_literal": "L4",
    "blocklist_spaced": "L4",
    "multi_char_sequence": "none (blind spot)",
}

#: Column order: methods first, then ablation variants of D (D_full == D).
COLUMNS = METHODS + tuple(name for name in VARIANTS if name != "D_full")


def benign_family(text: str, scripts: list[str]) -> str:
    """Group a benign sample by writing system (for per-family FPR)."""
    if text.isascii():
        return "benign_ascii_mixed_case" if text != text.lower() else "benign_ascii"
    present = set(scripts)
    if present & {"Hiragana", "Katakana"}:
        return "benign_japanese"
    if "Hangul" in present:
        return "benign_hangul"
    if "Han" in present:
        return "benign_han"
    if present == {"Cyrillic"}:
        return "benign_cyrillic"
    if present == {"Greek"}:
        return "benign_greek"
    if present == {"Latin"}:
        return "benign_accented_latin"
    return "benign_other"


def family_of(row: dict, result: AnalysisResult) -> str:
    """Return the attack family, or the derived benign family."""
    if row["label"] == "attack":
        return row["attack_type"]
    return benign_family(row["text"], result.scripts)


def run_variant_table() -> list[dict]:
    """Compute per-family flag rates for every method and ablation variant."""
    sources = {"core": load_dataset(DATASET_PATH), "suite": load_dataset(STAGE_SUITE_PATH)}
    default = create_default_pipeline()
    ablations = {
        name: build_variant(disabled)
        for name, disabled in VARIANTS.items()
        if name != "D_full"
    }

    counts: dict[tuple[str, str, str], dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    for source, rows in sources.items():
        for row in rows:
            result = default.analyze(row["text"])
            decisions = method_flags(result)
            for name, pipeline in ablations.items():
                decisions[name] = pipeline.analyze(row["text"]).risk in _FLAGGED
            summary_family = "ALL_ATTACKS" if row["label"] == "attack" else "ALL_BENIGN"
            for key in (
                (row["label"], family_of(row, result), source),
                (row["label"], summary_family, "combined"),
            ):
                counts[key]["n"] += 1
                for column in COLUMNS:
                    counts[key][column] += int(decisions[column])

    def order(key: tuple[str, str, str]) -> tuple:
        label, family, _ = key
        return (label, family.startswith("ALL_"), family)

    table = []
    for (label, family, source), tally in sorted(counts.items(), key=lambda item: order(item[0])):
        entry = {
            "label": label,
            "family": family,
            "source": source,
            "designed_stage": DESIGNED_STAGE.get(family, ""),
            "n": tally["n"],
        }
        for column in COLUMNS:
            entry[column] = round(tally[column] / tally["n"], 4)
        table.append(entry)
    return table


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    table = run_variant_table()
    write_csv(RESULTS_DIR / "variant_detection.csv", table)
    for entry in table:
        logger.info(
            "%-26s n=%3d %s", entry["family"], entry["n"],
            " ".join(f"{entry[c]:.2f}" for c in COLUMNS),
        )


if __name__ == "__main__":
    main()
