# Deployment

> **Local demo only.** The service binds to `127.0.0.1`. Browser origins
> are restricted, Host headers are checked, and store writes require a
> per-process admin token. There is no user-account login; local processes
> remain trusted. Never expose it to a network or a shared host.

## Prerequisites

- conda (Miniconda/Anaconda) or Python 3.11+ with pip
- Google Chrome (for the extension demo)
- Node.js (only for the four extension regression tests; no extension build step)

## 1. Environment

```bash
# Preferred: conda
conda env create -f environment.yml
conda activate comp4334-homoglyph

# Fallback: venv + pip
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-lock.txt

# Either way, install the core package in editable mode
pip install -e .
```

The tested Mac deployment uses the repository's ignored `.venv` (Python
3.11.5). `requirements-lock.txt` pins the tested Python dependencies,
including the optional diagram exporters. Launch and evaluation scripts
automatically prefer `.venv/bin/python` when present. The admin token is
new on each service start and is loaded by the admin page automatically.
A manual API client must read it from the same-origin admin page and send
`X-Local-Token` for watchlist/rule writes.

## 2. Unicode data

```bash
bash scripts/fetch_unicode_data.sh
# pins and records the version in data/unicode/VERSION (currently 16.0.0)
```

## 3. Run the service

```bash
bash scripts/run_service.sh
# or: python -m service.main
```

- Admin page: http://127.0.0.1:8000/admin
- Interactive API docs: http://127.0.0.1:8000/docs
- Every launch is a clean restart: the script terminates any process still
  listening on the port first (`NO_KILL=1` to skip, `PORT=<n>` for another
  port, `PYTHON_BIN=<path>` for another interpreter).

## 4. Load the Chrome extension

1. Open `chrome://extensions`.
2. Enable **Developer mode** (top right).
3. **Load unpacked** -> select the `extension/` directory.
4. Optional: open the extension's **Options** to change the server URL or
   the minimum risk level to highlight.

If the service is not running, the popup shows "service offline" and pages
are left untouched (fail-open).

## 5. Serve the demo site

```bash
python -m http.server 8080 --directory examples/demo_site
# then open http://127.0.0.1:8080/index.html and .../spoofed.html
```

`examples/demo_site/index.html` ends with a three-step presenter walkthrough;
`spoofed.html` is the attack catalog organized by pipeline stage.

## 6. CLI

```bash
python -m cli.main check "pаypal.com"          # single string (exit 1 if HIGH)
python -m cli.main batch inputs.txt -o out.jsonl
python -m cli.main evaluate experiments/datasets/homoglyph_dataset.csv
```

## 7. Reproduce experiments

```bash
bash scripts/run_experiments.sh
# regenerates both datasets (core seed 42, stage suite seed 43) and writes
# CSV + PNG artifacts to experiments/results/
# (PYTHON_BIN=<path> selects another interpreter)
```

## 8. Manual LLM review (OpenCode Go)

The hover card's **Ask LLM** button sends the flagged string (plus its
detector findings and page context) to an LLM for a binary dangerous/safe
second opinion. This is manual-only: the LLM is never called during
automatic scanning.

Configure the key in a local `.env` file at the repository root (already
gitignored; never commit a real key):

```bash
cp .env.example .env
# then edit .env:
#   UD_LLM_API_KEY=sk-...
#   UD_LLM_MODEL=deepseek-v4.1-flash        # default
#   UD_LLM_BASE_URL=https://opencode.ai/zen/go/v1  # default
```

Restart the service afterwards. The Dashboard shows "LLM review: on" once
configured. Without a key, the button answers with a configuration hint.

## Tests

```bash
python -m pytest tests -q
```

## 9. Report assets

```bash
.venv/bin/python scripts/render_report_diagrams.py
# SVG authoring sources plus vector PDF exports in report/figures/
.venv/bin/python scripts/update_report_tables.py
# Also called by run_experiments.sh after successful evaluation
cd report && latexmk
```

The ten screenshots in `report/figures/screenshots/` are real Chrome UI
captures, not generated illustrations. LaTeX clips their margins for
readability. Unresolved report details remain red.
