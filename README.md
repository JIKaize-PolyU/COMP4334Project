# Unicode Homoglyph Attack Detector

COMP 4334 semester project (Group 8). A layered detector for Unicode
homoglyph (look-alike character) phishing attacks, built on Unicode
Technical Standard #39 (UTS 39). One Python detection core drives three
entry points:

- **Local service** (FastAPI): REST API plus a small admin page for
  managing the trusted-name watchlist and custom regex rules.
- **Browser extension** (Chrome MV3): highlights high-risk Unicode text
  on every page — link targets, visible URLs, and usernames — with
  tooltips naming the exact characters and the rule that fired.
- **CLI** (Typer): single-string checks, batch scans, and experiment
  evaluation, sharing the same core as the service.

## Repository layout

| Path | Contents |
| --- | --- |
| `src/unicode_detector/` | Core detection package (pipeline stages + shared utilities) |
| `service/` | FastAPI application, REST API, Jinja2 admin pages |
| `cli/` | Typer command-line interface |
| `extension/` | Chrome MV3 extension (vanilla JS, no build step) |
| `experiments/` | Dataset generators (core set + stage-coverage suite), method comparison, ablation, per-variant detection table |
| `examples/demo_site/` | Local demo site with synthetic brands |
| `tests/` | Unit and integration tests (pytest) |
| `data/` | Unicode data files, watchlist, generated samples |
| `scripts/` | Setup and reproduction shell scripts |
| `docs/` | Architecture, changelog, deployment, team agreement |
| `report/` | Final project report (XeLaTeX workspace; build with `latexmk` inside `report/`) |

## Quickstart

```bash
# 1. Create the environment (conda preferred; pip fallback supported)
conda env create -f environment.yml
conda activate comp4334-homoglyph
# or: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-lock.txt

# 2. Install the core package in editable mode
pip install -e .

# 3. Download the pinned Unicode data files
bash scripts/fetch_unicode_data.sh

# 4. Start the local service (127.0.0.1 only)
bash scripts/run_service.sh
# Admin page: http://127.0.0.1:8000/admin

# 5. Use the CLI
python -m cli.main check "pаypal.com"

# 6. Load the extension: chrome://extensions -> Developer mode ->
#    "Load unpacked" -> select the extension/ directory
```

See `docs/DEPLOYMENT.md` for the full setup and demo walkthrough.

## Detection pipeline

| Stage | Name | What it does |
| --- | --- | --- |
| L1 | Normalization | IDNA/punycode decode, case folding + NFKC; flags invisible characters |
| L2 | Script mixing | Flags abnormal script combinations (e.g. Latin + Cyrillic) |
| L3 | Skeleton match | Builds a confusable skeleton (UTS 39) and matches it against the trusted-name list |
| L4 | Regex blocklist | User rules for known-malicious literal addresses (spacing-obfuscation tolerant) |
| L5 | Risk aggregation | Combines findings into LOW / MEDIUM / HIGH |

A manual **LLM second opinion** (OpenCode Go) is available on the extension's
hover card via an "Ask LLM" button: it judges whether a flagged string is a
genuine lure *in page context* and answers with a binary verdict plus a
3-line explanation. It only runs on demand; see `docs/DEPLOYMENT.md` §8.

Every warning identifies the suspicious character positions and the rule
that fired, so results are explainable rather than a bare verdict.

## Team

Group 8 — JI Kaize, ZHONG Yuanyi, FANG Xinran, WU Shihui.

Development rules for contributors are documented in `docs/AGREEMENT.md`.

## Verified local deployment

The backend and Chrome extension were exercised together on the local Mac;
see `docs/VALIDATION.md`. Launch scripts prefer the installed `.venv`.
The tested dependencies are pinned in `requirements-lock.txt`. The admin
protects store writes with a local token and rejects foreign browser origins.

The report includes editable SVG diagrams, vector PDF exports, ten actual
UI screenshots, and numeric tables regenerated from the evaluation CSVs.
Open report items remain marked in red.
