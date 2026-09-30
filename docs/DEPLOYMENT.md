# Deployment

> **Local demo only.** The service binds to `127.0.0.1` and has **no
> authentication**. Never expose it to a network or deploy it on a shared
> host.

## Prerequisites

- conda (Miniconda/Anaconda) or Python 3.11+ with pip
- Google Chrome (for the extension demo)

## 1. Environment

```bash
# Preferred: conda
conda env create -f environment.yml
conda activate comp4334-homoglyph

# Fallback: venv + pip
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Either way, install the core package in editable mode
pip install -e .
```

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
# regenerates the dataset (seed 42) and writes CSV + PNG artifacts to
# experiments/results/
```

## 8. Optional BERT classifier layer

Disabled by default. Enable via environment variables:

```bash
# Remote open-source guard API
export UD_BERT_ENABLED=true UD_BERT_BACKEND=http \
       UD_BERT_ENDPOINT=http://127.0.0.1:9100/classify

# Local transformers model (requires: pip install transformers torch)
export UD_BERT_ENABLED=true UD_BERT_BACKEND=local \
       UD_BERT_MODEL_NAME=distilbert-base-uncased
```

Expected remote endpoint contract: `POST {endpoint}` with
`{"text": "..."}` returning `{"label": "malicious"|"benign", "score": 0-1}`.

## Tests

```bash
python -m pytest tests -q
```
