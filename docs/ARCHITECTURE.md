# Architecture

## Overview

One Python detection core (`src/unicode_detector/`) drives three entry
points. The browser extension contains **no detection logic**: it collects
page text and renders the verdicts returned by the local service.

```
Browser                       Local machine (Python)
+------------------+          +-----------------------------------------+
| Content scripts  |  POST    | FastAPI service (127.0.0.1:8000)        |
| (collect text)   | -------> |  /api/v1/analyze                        |
| Highlighter      | <------- |  /api/v1/watchlist, /api/v1/rules       |
+------------------+  results |  Admin pages (Jinja2)                   |
        ^                     |        |                                |
        |                     |        v                                |
| Popup / Options  |          | DetectionPipeline (L1..L6)              |
+------------------+          |        |                                |
                              |   core/: unicode_data, watchlist, rules |
                              +-----------------------------------------+
                                        ^
CLI (Typer) -----------------------------+
Experiments runner ----------------------+
```

This single-core design fulfills the Proposal promise that "the same core
drives our command-line evaluation tool" and eliminates logic drift
between languages.

## The detection pipeline

`pipeline/base.py` defines the `PipelineStage` protocol and a mutable
`PipelineContext` threaded through stages. Each stage appends structured
`LayerFinding` objects (layer, fired rule, character positions, evidence).

| Order | Stage (file) | Output |
| --- | --- | --- |
| L1 | `stage_normalization.py` | IDNA/punycode decode (browsers encode Unicode domains), case fold, NFKC; findings: `punycode_domain`, `normalization_altered`, `invisible_character` |
| L2 | `stage_script_mixing.py` | Script inventory; finding `mixed_scripts` with the deviating character offsets (dominant script = per-character majority; Common/Inherited neutral) |
| L3 | `stage_skeleton_match.py` | UTS #39-style skeleton; findings `confusable_characters` (informational) and `trusted_name_skeleton_match` (HIGH evidence) |
| L4 | `stage_regex_rules.py` | User-defined regex rules; finding per match |
| L5 | `stage_classifier.py` | Optional pluggable classifier (BERT); default passthrough |
| L6 | `stage_risk.py` | Aggregates findings into LOW / MEDIUM / HIGH |

### Design decisions worth knowing

- **Skeletons use single-code-point mappings only (SL/SA).** Multi-char
  mappings like `m -> rn` are excluded: applying them would rewrite
  legitimate ASCII (`paypal.com` -> `paypal.corn`) and break symmetry with
  trusted-name skeletons. The cost is a known blind spot for
  multi-char-sequence attacks, which the evaluation quantifies.
- **`confusable_characters` is informational.** Nearly every non-ASCII
  character has a documented look-alike, so mere presence cannot escalate
  risk without flooding benign multilingual text with false alarms.
  Escalation requires corroborating structure (script mixing, invisible
  characters) or a trusted-name match.
- **Risk rules are a course-project heuristic**, not a trained model:
  HIGH on `trusted_name_skeleton_match` / regex hit / classifier verdict;
  MEDIUM on `mixed_scripts` / `invisible_character` /
  `normalization_altered`; LOW otherwise.
- **Classifier failures fail open.** Timeouts and malformed responses are
  logged and skipped so a dead endpoint never blocks detection.

## Core shared modules (`core/`)

| Module | Responsibility |
| --- | --- |
| `config.py` | `Settings` (pydantic-settings, `UD_` env prefix); path resolution; Unicode version lookup |
| `models.py` | `LayerFinding`, `AnalysisResult`, request/response schemas |
| `unicode_data.py` | Parses pinned `confusables.txt` and `Scripts.txt`; skeleton builder; script lookup (binary search) |
| `char_info.py` | Per-character metadata (code point, name, category, invisibility) for explainability |
| `idna.py` | Punycode A-label -> U-label decoding for domain-like inputs |
| `watchlist.py` | Trusted-name store: CSV persistence, CRUD, skeleton index |
| `rules.py` | User regex rule store: JSON persistence, validation, matching |
| `metrics.py` | Binary classification metrics shared by CLI and experiments |

## Service and admin pages

`service/main.py` builds the app: REST routers under `/api/v1`, Jinja2
admin pages under `/admin`, static assets under `/admin/static`. The app
binds to `127.0.0.1` only. The admin pages (dashboard, watchlist, rules)
call the same REST API a third party would use; the dashboard quick-test
box posts to `/api/v1/analyze`.

## Browser extension (Chrome MV3)

| File | Role |
| --- | --- |
| `content/collector.js` | Extracts link targets, visible URLs, usernames; asks the service worker for analysis |
| `content/highlighter.js` | Applies risk-colored outlines and tooltips (character positions + fired rules) |
| `background/service_worker.js` | Sole HTTP client; batches texts, 3 s timeout, offline fail-open |
| `popup/` | Service status, per-page summary, enable toggle, rescan, admin link |
| `options/` | Server URL and minimum-risk threshold |

Highlight classes: HIGH = red outline + fill; MEDIUM = amber outline;
LOW = dashed grey underline (below the default display threshold).

## Data and reproducibility

- Unicode data pinned to **16.0.0** (`data/unicode/VERSION`), fetched by
  `scripts/fetch_unicode_data.sh`.
- Dataset (`experiments/datasets/homoglyph_dataset.csv`, 700 rows) is
  generated deterministically (seed 42) by `experiments/datasets/generator.py`.
- `scripts/run_experiments.sh` reproduces every CSV/PNG in
  `experiments/results/`.

## Failure modes and limits (honest list)

- Whole-string spoofs in one non-Latin script are caught only when the
  skeleton matches a trusted name.
- Multi-char sequence tricks (`rn` for `m`) evade the skeleton stage.
- Detection depends on the watchlist; unknown brands are not protected.
- Visual similarity is font-dependent; Unicode data versions drift.
- The evaluation set is synthetic; real-world distributions differ.
