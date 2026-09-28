#!/usr/bin/env bash
# One-command reproduction of every experiment artifact:
#   1. generate the labeled dataset (deterministic, seed 42)
#   2. run the A/B/C/D method comparison + attack-strength analysis
#   3. run the ablation study
# Outputs land in experiments/results/ (CSV + PNG).
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-python}"

echo "[1/3] Generating dataset"
"$PYTHON_BIN" -m experiments.datasets.generator

echo "[2/3] Running method comparison"
"$PYTHON_BIN" -m experiments.evaluation.runner

echo "[3/3] Running ablation study"
"$PYTHON_BIN" -m experiments.evaluation.ablation

echo "Done. Results in experiments/results/"
