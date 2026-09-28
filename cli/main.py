"""Typer CLI for the Unicode homoglyph detector.

Commands:
    check     Analyze one string and print an explainable report.
    batch     Analyze every line of a text file.
    evaluate  Score a labeled CSV dataset against the detector.

The CLI builds its pipeline through the same factory as the FastAPI
service, so results are identical across entry points.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Optional

import typer

from unicode_detector.core.config import Settings
from unicode_detector.core.metrics import compute_binary_metrics
from unicode_detector.core.models import AnalysisResult, RiskLevel
from unicode_detector.pipeline.factory import create_default_pipeline

app = typer.Typer(
    name="unicode-detector",
    help="Detect Unicode homoglyph attacks in domains, filenames, and usernames.",
    no_args_is_help=True,
)

#: Risk levels counted as "flagged" by the evaluate command.
_FLAGGED = {RiskLevel.MEDIUM, RiskLevel.HIGH}


def _print_result(result: AnalysisResult) -> None:
    """Render one analysis result as a human-readable report."""
    typer.echo(f"Input:    {result.text}")
    typer.echo(f"Risk:     {result.risk.value.upper()}")
    typer.echo(f"Normalized: {result.normalized}")
    if result.scripts:
        typer.echo(f"Scripts:  {', '.join(result.scripts)}")
    if result.skeleton is not None:
        typer.echo(f"Skeleton: {result.skeleton}")
    if result.matched_trusted_name:
        typer.echo(f"Impersonates: {result.matched_trusted_name}")
    if not result.findings:
        typer.echo("Findings: none")
        return
    typer.echo("Findings:")
    for finding in result.findings:
        positions = f" positions={finding.positions}" if finding.positions else ""
        typer.echo(f"  - [{finding.layer}] {finding.rule}{positions}")
        if finding.evidence:
            typer.echo(f"      {finding.evidence}")


@app.command()
def check(
    text: str = typer.Argument(..., help="String to analyze, e.g. a domain name."),
    as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
) -> None:
    """Analyze a single string and print an explainable report."""
    pipeline = create_default_pipeline(Settings())
    result = pipeline.analyze(text)
    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        _print_result(result)
    raise typer.Exit(code=1 if result.risk == RiskLevel.HIGH else 0)


@app.command()
def batch(
    file: Path = typer.Argument(..., help="UTF-8 text file, one string per line."),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Write JSONL results to this file."
    ),
) -> None:
    """Analyze every non-empty line of a file."""
    texts = [
        line.strip()
        for line in file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    pipeline = create_default_pipeline(Settings())
    results = pipeline.analyze_batch(texts)

    counts = {level: 0 for level in RiskLevel}
    lines = []
    for result in results:
        counts[result.risk] += 1
        lines.append(result.model_dump_json())
        _print_result(result)
        typer.echo("---")
    typer.echo(
        f"Analyzed {len(results)} strings: "
        f"high={counts[RiskLevel.HIGH]} "
        f"medium={counts[RiskLevel.MEDIUM]} "
        f"low={counts[RiskLevel.LOW]}"
    )
    if output:
        output.write_text("\n".join(lines) + "\n", encoding="utf-8")
        typer.echo(f"Wrote {output}")


@app.command()
def evaluate(
    dataset: Path = typer.Argument(
        ..., help="CSV with columns: text,label (label: attack|benign)."
    ),
    output: Optional[Path] = typer.Option(
        None, "--output", "-o", help="Write per-sample JSONL predictions."
    ),
) -> None:
    """Score a labeled dataset and print precision/recall/F1/FPR."""
    rows = [
        row
        for row in csv.DictReader(dataset.read_text(encoding="utf-8").splitlines())
        if row.get("text") and row.get("label") in {"attack", "benign"}
    ]
    pipeline = create_default_pipeline(Settings())

    labels: list[str] = []
    flags: list[bool] = []
    predictions = []
    for row in rows:
        result = pipeline.analyze(row["text"])
        flagged = result.risk in _FLAGGED
        labels.append(row["label"])
        flags.append(flagged)
        predictions.append(
            json.dumps(
                {
                    "text": row["text"],
                    "label": row["label"],
                    "risk": result.risk.value,
                    "flagged": flagged,
                }
            )
        )

    metrics = compute_binary_metrics(labels, flags)
    typer.echo(
        f"Samples:   {metrics.total} "
        f"(tp={metrics.tp} fp={metrics.fp} tn={metrics.tn} fn={metrics.fn})"
    )
    typer.echo(f"Precision: {metrics.precision:.4f}")
    typer.echo(f"Recall:    {metrics.recall:.4f}")
    typer.echo(f"F1:        {metrics.f1:.4f}")
    typer.echo(f"FPR:       {metrics.fpr:.4f}")

    if output:
        output.write_text("\n".join(predictions) + "\n", encoding="utf-8")
        typer.echo(f"Wrote {output}")


if __name__ == "__main__":
    app()
