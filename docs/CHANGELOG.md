# Changelog

All notable changes to this project are documented here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Local integration and report completion
- Remove case-only normalization warnings while preserving compatibility warnings.
- Match the preserved pre-normalization skeleton when normalization loses a target.
- Restrict API browser origins and Host headers; protect store writes with a per-process local admin token.
- Keep manual review cards visible and retain their responses on reopen.
- Isolate popup counts by tab, reset skipped/offline scans, and rescan after settings changes.
- Add editable SVG/vector PDF diagrams, ten real Chrome screenshots, CSV-derived report tables, and a local validation record.
- Pin tested dependencies in requirements-lock.txt and prefer the repository .venv in launcher scripts.
- Validation: 108 Python tests and 4 JavaScript regression tests pass; live Chrome/backend/LLM flow checked.
- Current combined-set result: precision 99.3%, recall 93.0%, F1 96.0%, FPR 1.2%; core-set headline scores are unchanged.


### Added
- Manual LLM review (OpenCode Go): the extension hover card gains an
  "Ask LLM" button; the local service posts the flagged string, its
  detector findings, and the page context to `POST /api/v1/llm-review`
  and returns a binary dangerous/safe verdict with a <=3-line
  explanation. Manual-only; never called during automatic scanning.
- Admin dashboard "LLM second opinion" panel with configuration status.
- Demo site: phishing-email page with a switchable embedded variant to
  demonstrate context-aware review.
- Extension site whitelist (default: the admin backend itself), editable
  in Options plus a one-click popup button.
- Attack catalog on the demo site is grouped by intercepting stage;
  invisible-character and mixed-script case pages added.
- Stage-coverage suite (`experiments/datasets/stage_suite.csv`, 210 rows,
  seed 43): invisible-insertion, compatibility-form, punycode A-label,
  and blocklist (literal + spaced) attack families, plus a mixed-case
  benign probe. The core dataset is unchanged.
- Raw non-ASCII baseline A0 (input as received) next to A1 (non-ASCII
  after L1 normalization).
- Ablation now covers all four detection stages (-L1 via a passthrough
  control, -L2, -L3, -L4) on the core and combined sets.
- Per-variant detection table (`experiments/evaluation/variant_table.py`
  -> `variant_detection.csv`): every attack/benign family against every
  method and ablation variant.
- Final report draft in `report/` (XeLaTeX, build with `latexmk` inside
  `report/`); architecture diagrams and demo screenshots are
  placeholders, and every open item is marked in red.

### Changed
- The automatic pipeline drops the placeholder BERT stage; the manual
  LLM review replaces the classifier concept. Health endpoint exposes
  `llm_configured` instead of `bert_enabled`.
- Blocklist (L4) hits render as whole-string high risk in the card and
  admin quick test instead of per-layer character tables.
- Demo site switched to a light theme; admin pages likewise.
- Method `A_non_ascii` renamed `A1_normalized_non_ascii`; its docstring
  now states that it tests the L1 output (it always did). Ablation variant
  names are now `D_no_L1`..`D_no_L4`.

### Earlier evaluation snapshot before the local-validation fixes (seeds 42/43)
- Core dataset (700): A0 raw non-ASCII P=0.790 R=0.895 F1=0.839
  FPR=0.317; A1 equals the former A; B, C, and D are unchanged
  (D: P=0.989 R=0.900 F1=0.942 FPR=0.013).
- Combined set (910): D P=0.923 R=0.930 F1=0.927 FPR=0.129; 40 of its
  44 false positives are the mixed-case benign probe.
- Ablation on the combined set: recall 0.768 without L1, 0.860 without
  L2, 0.889 without L3, 0.842 without L4.

## [0.1.0] - 2026-09-28

Initial working version of the full system.

### Added
- Core detection package `unicode_detector` with a six-stage pipeline:
  normalization (IDNA/punycode decode, case folding, NFKC, invisible
  character detection), script-mixing analysis, confusable skeleton
  matching against the trusted-name watchlist, user regex rules, optional
  classifier layer, and LOW/MEDIUM/HIGH risk aggregation.
- Pluggable classifier interface (`BaseClassifier`) with HTTP and local
  transformers adapters; disabled by default (`NullClassifier`).
- FastAPI local service (127.0.0.1 only): `/api/v1/analyze`,
  `/api/v1/health`, watchlist CRUD (incl. bulk import), regex rule CRUD
  with a live pattern-test endpoint; Jinja2 admin pages (dashboard,
  watchlist, rules).
- Chrome MV3 extension: content collector (link targets, visible URLs,
  usernames), risk-colored highlighter with explainable tooltips,
  background service worker with timeout fail-open, popup and options
  pages.
- Typer CLI: `check`, `batch`, `evaluate`, sharing the same core.
- Deterministic dataset generator (seed 42): 700 labeled samples
  (400 attack / 300 benign, incl. multilingual benign names and two
  skeleton-breaking attack categories).
- Experiment suite: A/B/C/D method comparison, attack-strength grouping,
  and an ablation study, with CSV and PNG outputs under
  `experiments/results/`.
- Local demo site (`examples/demo_site/`) with synthetic brands and a
  presenter walkthrough page.
- Documentation: README, ARCHITECTURE, DEPLOYMENT, AGREEMENT, and this
  changelog.
- Unicode data pinned to version 16.0.0 (`data/unicode/VERSION`).

### Evaluation snapshot (seed 42 dataset)
- A non-ASCII baseline: P=0.789 R=0.887 F1=0.835 FPR=0.317
- B script mixing: P=0.988 R=0.820 F1=0.896 FPR=0.013
- C skeleton match: P=1.000 R=0.590 F1=0.742 FPR=0.000
- D combined: P=0.989 R=0.900 F1=0.942 FPR=0.013
- Ablation: removing script mixing drops recall to 0.800; removing the
  skeleton stage drops recall to 0.843.
