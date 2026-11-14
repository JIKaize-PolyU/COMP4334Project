#!/usr/bin/env bash
# One-command reproduction of every experiment artifact:
#   1. generate the labeled core dataset and the stage-coverage suite
#      (deterministic, seed 42 / 43)
#   2. run the A0/A1/B/C/D method comparison + attack-strength analysis
#   3. run the ablation study (-L1 / -L2 / -L3 / -L4)
#   4. build the per-variant detection table
# Outputs land in experiments/results/ (CSV + PNG).
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -x .venv/bin/python ]; then
  PYTHON_BIN="${PYTHON_BIN:-.venv/bin/python}"
else
  PYTHON_BIN="${PYTHON_BIN:-python}"
fi

echo "[1/4] Generating datasets"
"$PYTHON_BIN" -m experiments.datasets.generator

echo "[2/4] Running method comparison"
"$PYTHON_BIN" -m experiments.evaluation.runner

echo "[3/4] Running ablation study"
"$PYTHON_BIN" -m experiments.evaluation.ablation

echo "[4/4] Building per-variant detection table"
"$PYTHON_BIN" -m experiments.evaluation.variant_table

echo "Done. Results in experiments/results/"
"$PYTHON_BIN" scripts/update_report_tables.py
echo "Report table rows updated from the generated CSV files."
