# Changelog

All notable changes to this project are documented here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
