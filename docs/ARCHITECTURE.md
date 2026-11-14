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
| Popup / Options  |          | DetectionPipeline (L1..L5)              |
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
| L4 | `stage_regex_rules.py` | User regex blocklist for known-malicious literal addresses; also matches a whitespace-stripped copy to catch spacing obfuscation |
| L5 | `stage_risk.py` | Aggregates findings into LOW / MEDIUM / HIGH |

Beside the automatic pipeline sits the **manual LLM review** (never part of
scanning): the extension card's "Ask LLM" button posts to
`POST /api/v1/llm-review`, the service re-runs the pipeline on the string
for fresh evidence, builds a prompt (string + findings + variants + page
context) and asks OpenCode Go (`review/` module) for a binary
dangerous/safe verdict with an explanation of at most 3 lines. The verdict
is advisory and never changes the rule-based risk level.

### The stages in plain language

- **L1 Normalization -- "make fair comparisons possible."** The same
  visible text can be encoded in many ways (fullwidth `ａ` vs `a`, an accent
  as one code point or two, a Unicode domain shown to users vs the
  `xn--` punycode the browser actually stores). L1 converts the input to
  one canonical form first, so later stages compare like with like. It also
  catches characters that render as nothing at all (zero-width spaces).
- **L2 Script mixing -- "one name should come from one alphabet."** Every
  character belongs to a writing system (Latin, Cyrillic, Han, ...).
  Legitimate names stick to one; a "Latin-looking" domain secretly
  containing Cyrillic letters is the classic homoglyph pattern. Digits and
  punctuation are neutral and ignored.
- **L3 Skeleton match -- "compare visual fingerprints."** Replace every
  character with its canonical look-alike (per the official confusables
  table): `pаypаl.com` and `paypal.com` then reduce to the same skeleton.
  If the skeleton equals a trusted name's skeleton but the raw strings
  differ, someone is impersonating that name.
- **L4 User rules -- "the blocklist for known-bad addresses."** Some lures
  have no look-alikes at all (a plain `aattacker.com` that chat messages
  tell victims to visit, often spaced out to dodge filters). User regex
  rules catch these literally-known-bad strings; spacing obfuscation is
  stripped before matching.
- **L5 Risk aggregation -- "how sure are we?"** Confirmed impersonation
  (skeleton match, blocklist hit) is HIGH; suspicious
  structure without a known target (script mixing, invisible characters) is
  MEDIUM; otherwise LOW.

### Design decisions worth knowing

- **Skeletons use single-code-point targets only.** This prototype keeps
  comparisons length-preserving and excludes sequence expansions such as
  `m -> rn`. Consistent expansion on both input and watchlist would be
  possible; the present subset leaves multi-character attacks undetected.
- **`confusable_characters` is informational.** Nearly every non-ASCII
  character has a documented look-alike, so mere presence cannot escalate
  risk without flooding benign multilingual text with false alarms.
  Escalation requires corroborating structure (script mixing, invisible
  characters) or a trusted-name match.
- **Risk rules are a course-project heuristic**, not a trained model:
  HIGH on `trusted_name_skeleton_match` / regex blocklist hit;
  MEDIUM on `mixed_scripts` / `invisible_character` /
  `normalization_altered`; LOW otherwise.
- **LLM review failures fail soft.** Endpoint or parse errors surface as a
  friendly "unavailable" note on the card; detection is never affected.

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
- Core dataset (`experiments/datasets/homoglyph_dataset.csv`, 700 rows) is
  generated deterministically (seed 42) by `experiments/datasets/generator.py`;
  the stage-coverage suite (`stage_suite.csv`, 210 rows, seed 43) adds the
  L1 and L4 attack families plus a mixed-case benign probe.
- `scripts/run_experiments.sh` reproduces every CSV/PNG in
  `experiments/results/`: method comparison (A0/A1/B/C/D), attack
  strength, ablation (-L1..-L4), and the per-variant detection table.

## Failure modes and limits (honest list)

- Whole-string spoofs in one non-Latin script are caught only when the
  skeleton matches a trusted name.
- Multi-char sequence tricks (`rn` for `m`) evade every stage (0/40 in
  the core dataset).
- Detection depends on the watchlist; unknown brands are not protected.
- Case-only changes are no longer warnings: all 40 mixed-case benign
  probes stay LOW. NFKC compatibility changes still raise MEDIUM.
- L2 treats every script mixture alike and flags normal Japanese
  (Kana + Han; 4/17 Japanese benign names in the core dataset).
- L3 checks the preserved pre-normalization source when the normalized
  skeleton has no target. This recovers all 84 previously lost core-set
  targets. Raw-match evidence lists source code points without attaching
  raw positions to a transformed string.
- The service allows local-admin and Chrome-extension browser origins,
  rejects other Origin values and non-local Host headers, and protects
  store edits with a random per-process admin token. Other local processes
  and installed extensions remain within the trust boundary.
- Visual similarity is font-dependent; Unicode data versions drift (the
  pinned 16.0.0 file maps palochka U+04CF to `i`, 17.0.0 maps it to `l`).
  NFKC and case folding come from Python's `unicodedata` (Unicode 14.0.0
  on Python 3.11).
- The evaluation sets are synthetic; real-world distributions differ.

## Verified local integration

See `docs/VALIDATION.md` for the 14 November 2026 Chrome/backend check.
The review card stays open for a requested review and retains its result.
Scan summaries are per tab, clear when scanning is disabled/excluded/offline,
and settings changes trigger rescans in loaded pages.

Report diagrams are editable SVGs in `report/figures/`; matching vector
PDFs are exported by `scripts/render_report_diagrams.py`. Numeric table
rows are regenerated from evaluation CSVs by `scripts/update_report_tables.py`.
