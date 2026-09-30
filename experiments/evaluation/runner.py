"""Experiment runner: compare detection methods A0/A1/B/C/D on the dataset.

Methods (all derived from one pipeline run per sample, so results are
strictly comparable):

- **A0 -- raw non-ASCII baseline**: flags any input string containing a
  non-ASCII character, exactly as received. The naive filter our proposal
  benchmarks against.
- **A1 -- non-ASCII after L1**: the same test applied to the L1 output
  (punycode decoded, case folded, NFKC). Separating A0 from A1 shows that
  normalization is preprocessing: it recovers punycode spoofs but folds
  compatibility-form spoofs back to plain ASCII.
- **B -- script mixing**: flags strings with more than one real script.
- **C -- skeleton match**: flags strings whose skeleton equals a trusted
  name's skeleton while the raw string differs.
- **D -- combined pipeline**: the full stage chain (MEDIUM or HIGH verdict
  counts as flagged).

Outputs (under ``experiments/results/``):

- ``method_comparison.csv`` -- precision/recall/F1/FPR per method
- ``attack_strength.csv`` -- recall grouped by substitution count and
  attack type for the combined method
- ``method_comparison.png`` / ``attack_strength.png`` -- figures for the
  report
"""

from __future__ import annotations

import csv
import logging
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless rendering for reproducibility scripts
import matplotlib.pyplot as plt

from unicode_detector.core.config import PROJECT_ROOT, Settings
from unicode_detector.core.metrics import compute_binary_metrics
from unicode_detector.core.models import AnalysisResult, RiskLevel
from unicode_detector.pipeline.factory import create_default_pipeline

logger = logging.getLogger(__name__)

DATASET_PATH = PROJECT_ROOT / "experiments" / "datasets" / "homoglyph_dataset.csv"
STAGE_SUITE_PATH = PROJECT_ROOT / "experiments" / "datasets" / "stage_suite.csv"
RESULTS_DIR = PROJECT_ROOT / "experiments" / "results"

_FLAGGED = {RiskLevel.MEDIUM, RiskLevel.HIGH}

#: Method keys in report order (baselines first, full pipeline last).
METHODS = (
    "A0_raw_non_ascii",
    "A1_normalized_non_ascii",
    "B_script_mixing",
    "C_skeleton_match",
    "D_combined",
)


def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    """Load the labeled dataset CSV."""
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def method_flags(result: AnalysisResult) -> dict[str, bool]:
    """Derive every method decision from one pipeline result."""
    rules = {finding.rule for finding in result.findings}
    return {
        "A0_raw_non_ascii": any(not char.isascii() for char in result.text),
        "A1_normalized_non_ascii": any(not char.isascii() for char in result.normalized),
        "B_script_mixing": "mixed_scripts" in rules,
        "C_skeleton_match": "trusted_name_skeleton_match" in rules,
        "D_combined": result.risk in _FLAGGED,
    }


def run_method_comparison(rows: list[dict]) -> tuple[list[dict], list[AnalysisResult]]:
    """Score every method over the dataset; return one metrics dict each."""
    pipeline = create_default_pipeline(Settings())
    labels = [row["label"] for row in rows]
    flags_by_method: dict[str, list[bool]] = defaultdict(list)
    results: list[AnalysisResult] = []
    for row in rows:
        result = pipeline.analyze(row["text"])
        results.append(result)
        for method, flagged in method_flags(result).items():
            flags_by_method[method].append(flagged)

    table = []
    for method in METHODS:
        metrics = compute_binary_metrics(labels, flags_by_method[method])
        table.append({"method": method, **metrics.to_dict()})
    return table, results


def run_attack_strength(rows: list[dict], results: list[AnalysisResult]) -> list[dict]:
    """Group combined-method recall by substitution count and attack type."""
    groups: dict[str, dict[str, int]] = defaultdict(lambda: {"attack": 0, "caught": 0})
    for row, result in zip(rows, results):
        if row["label"] != "attack":
            continue
        caught = result.risk in _FLAGGED
        for key in (
            f"substitutions={row['num_substitutions']}",
            f"attack_type={row['attack_type']}",
        ):
            groups[key]["attack"] += 1
            groups[key]["caught"] += int(caught)
    table = []
    for key, counts in sorted(groups.items()):
        recall = counts["caught"] / counts["attack"] if counts["attack"] else 0.0
        table.append({"group": key, "attacks": counts["attack"], "recall": round(recall, 4)})
    return table


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    logger.info("Wrote %s", path)


def plot_method_comparison(table: list[dict], output: Path) -> None:
    """Bar chart of precision/recall/F1/FPR per method."""
    methods = [row["method"] for row in table]
    metric_names = ["precision", "recall", "f1", "fpr"]
    width = 0.2
    x = range(len(methods))
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for offset, metric in enumerate(metric_names):
        values = [row[metric] for row in table]
        ax.bar([i + offset * width for i in x], values, width, label=metric.upper())
    ax.set_xticks([i + 1.5 * width for i in x])
    ax.set_xticklabels(methods, rotation=12)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Detection method comparison")
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)
    logger.info("Wrote %s", output)


def plot_attack_strength(table: list[dict], output: Path) -> None:
    """Bar chart of recall by attack group for the combined method."""
    groups = [row["group"] for row in table]
    recalls = [row["recall"] for row in table]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(groups, recalls, color="#3B82F6")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Recall")
    ax.set_title("Combined method recall by attack group")
    ax.tick_params(axis="x", rotation=25)
    fig.tight_layout()
    fig.savefig(output, dpi=150)
    plt.close(fig)
    logger.info("Wrote %s", output)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    rows = load_dataset()
    comparison, results = run_method_comparison(rows)
    write_csv(RESULTS_DIR / "method_comparison.csv", comparison)
    plot_method_comparison(comparison, RESULTS_DIR / "method_comparison.png")

    strength = run_attack_strength(rows, results)
    write_csv(RESULTS_DIR / "attack_strength.csv", strength)
    plot_attack_strength(strength, RESULTS_DIR / "attack_strength.png")

    for row in comparison:
        logger.info(
            "%s: P=%.3f R=%.3f F1=%.3f FPR=%.3f",
            row["method"], row["precision"], row["recall"], row["f1"], row["fpr"],
        )


if __name__ == "__main__":
    main()
