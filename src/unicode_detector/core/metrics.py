"""Binary classification metrics shared by the CLI and the experiment suite.

A sample counts as *flagged* when its risk verdict is MEDIUM or HIGH and
*attack* when its dataset label is ``attack``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BinaryMetrics:
    """Confusion-matrix counts and derived scores."""

    total: int
    tp: int
    fp: int
    tn: int
    fn: int
    precision: float
    recall: float
    f1: float
    fpr: float

    def to_dict(self) -> dict:
        """Return a JSON-serializable view (used for CSV/JSONL output)."""
        return asdict(self)


def compute_binary_metrics(labels: list[str], flagged: list[bool]) -> BinaryMetrics:
    """Compute precision/recall/F1/FPR from labels and flag decisions.

    Args:
        labels: Dataset labels (``"attack"`` or ``"benign"``).
        flagged: Parallel list of detector decisions.
    """
    if len(labels) != len(flagged):
        raise ValueError("labels and flagged must have equal length")
    tp = fp = tn = fn = 0
    for label, is_flagged in zip(labels, flagged):
        attack = label == "attack"
        tp += bool(is_flagged and attack)
        fp += bool(is_flagged and not attack)
        tn += bool(not is_flagged and not attack)
        fn += bool(not is_flagged and attack)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return BinaryMetrics(
        total=len(labels),
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        precision=precision,
        recall=recall,
        f1=f1,
        fpr=fpr,
    )
