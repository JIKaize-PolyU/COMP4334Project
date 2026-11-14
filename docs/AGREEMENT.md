# Team Development Agreement

COMP 4334 Group 8 — JI Kaize, ZHONG Yuanyi, FANG Xinran, WU Shihui.

These rules keep the codebase consistent across four contributors. They
apply to every commit; reviewers should reject PRs that violate them.

## 1. Language

- **All artifacts are in English, no exceptions.** Code, identifiers,
  comments, docstrings, documentation, UI text, dataset labels, and commit
  messages must be English. Reviewers should grep for CJK characters
  before approving.
- Discussion in chat may use any language; the repository may not.

## 2. Module layout

- No flat dumping of files. Top-level modules: `src/unicode_detector/`,
  `service/`, `cli/`, `extension/`, `experiments/`, `examples/`,
  `tests/`, `scripts/`, `data/`, `docs/`, `report/` (final report
  LaTeX sources; build output stays in `report/build/`).
- Detection stages live one-per-file in `src/unicode_detector/pipeline/`;
  shared utilities live in `src/unicode_detector/core/`. New detection
  capability = new stage file, never an if-branch inside another stage.
- The extension contains **no detection logic**. All analysis happens in
  the Python core.

## 3. Code style

- Python 3.11+, type hints on public functions, Google-style docstrings
  on every module and public API.
- No copying code from the internet (course rule); write it yourself or
  use a library with attribution in comments.
- Keep functions short and single-purpose; prefer dataclasses/Pydantic
  models over loose dicts crossing module boundaries.

## 4. Testing

- Every new module ships with unit tests in `tests/unit/`; every new API
  or CLI command ships with an integration test in `tests/integration/`.
- `python -m pytest tests -q` must pass before committing.
- Tests never mutate seed data: use the `settings` fixture, which
  redirects writable stores to a temp directory.

## 5. Data and reproducibility

- Unicode data files are downloaded only via
  `scripts/fetch_unicode_data.sh`; the version in `data/unicode/VERSION`
  must be cited in any experiment write-up.
- Evaluation datasets are regenerated with their fixed seeds (core
  dataset 42, stage-coverage suite 43); hand edits to
  `homoglyph_dataset.csv` or `stage_suite.csv` are forbidden. Changes to
  the suite must leave the core dataset unchanged (enforced by
  `tests/unit/test_experiments.py`).
- Generated artifacts (`experiments/results/`, `data/samples/`) are
  gitignored; scripts must be able to reproduce them from scratch.

## 6. Git discipline

- Commit messages: imperative mood, English, e.g. `Add regex rule CRUD
  endpoints`. Reference the module when helpful (`pipeline:`,
  `extension:`).
- Do not commit generated artifacts, virtualenvs, or editor files.
- Work on feature branches; merge after at least one teammate reviews.

## 7. Scope control (what we agreed NOT to build)

- No training of ML models (the optional LLM review is manual and advisory).
- No performance/scalability experiments (RQ4) or deep threshold sweeps.
- No real-world crawling or testing against live sites; the demo uses the
  local synthetic demo site only.
