# Local integration validation

Validated on 14 November 2026 (Hong Kong), on the local Mac, using Chrome
157.0.8103.52, Python 3.11.5 and Unicode normalization tables 14.0.0. Detection
mapping files remain pinned to Unicode 16.0.0. The final deployment uses
`.venv`; `requirements-lock.txt` records the tested Python packages.

## Automated checks

- `python -m pytest tests -q`: 108 passed (63 unit, 45 integration).
- `node --test tests/extension/frontend.test.cjs`: 4 passed, using Node's
  built-in runner and API/DOM doubles.
- JavaScript syntax checks passed for the worker, collector, highlighter,
  popup, options and admin scripts.
- `bash scripts/run_experiments.sh` regenerated both fixed datasets,
  method comparison, attack-strength analysis, ablations and variant table.
  Dataset records matched the tracked seeds; original formatting was restored.
- `scripts/update_report_tables.py` exports the report's numeric table rows
  from those CSVs. No report score was estimated by hand.
- XeLaTeX builds the report with the actual diagrams and screenshots.

## Native Chrome and backend checks

The unpacked extension was loaded into Chrome and exercised through native
computer-use controls against the running loopback services. No live
attack target was visited.

| Check | Observed result |
| --- | --- |
| L1 invisible username | MEDIUM card identifies U+200B |
| Punycode admin quick test | HIGH; decoded PayPal target and L1 signal shown |
| L2 mixed scripts | MEDIUM; U+0440/U+0430 evidence without a target |
| L3 PayPal spoof | HIGH; target paypal.com and two variant rows |
| L4 known-bad address | HIGH; whole-address blocklist card |
| Multi-character blind spot | rnicrosoft.com remains unhighlighted |
| Legitimate control page | No warnings; accented Latin and Han names remain clean |
| Live manual review | OpenCode Go deepseek-v4.1-flash returned DANGEROUS with an explanation |
| Review card lifecycle | Answer remained visible after the request; close/dismiss behavior exercised |
| Attack-page popup | Service online; 17 suspicious strings; highest HIGH |
| Enable toggle | Disabled: no highlights and 0/LOW; enabled: 17/HIGH |
| Site whitelist | Adding the demo origin removed warnings and reset count to 0 |
| Options | Restored default admin-only whitelist; HIGH-only hid MEDIUM cards while retaining HIGH; restored MEDIUM default |
| Tab separation | Control tab showed 0/LOW independently of the attack tab |
| Email variant switcher | Legitimate link unflagged; known-bad link highlighted after rescan |
| Backend unavailable | Popup reported offline and 0/LOW; the page remained usable |
| Backend restarted | Popup returned online and attack count recovered to 17/HIGH |
| Watchlist UI | Added and removed course-smoke.example; count returned to 121 |
| Rules UI | Live tester matched temporary pattern; add/toggle/delete succeeded; count returned to 4 |

Temporary store records were removed through the admin. Their final semantic
contents were checked against the repository seeds, and original seed
formatting was restored. The services remain bound to 127.0.0.1, on ports
8000 (backend) and 8080 (demo). The LLM key is in the ignored, owner-readable
local `.env` and is absent from browser assets and report artifacts.

## Reproduced detector results

| Set | TP | FP | FN | Precision | Recall | F1 | FPR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Core, 700 | 360 | 4 | 40 | 98.9% | 90.0% | 94.2% | 1.3% |
| Combined, 910 | 530 | 4 | 40 | 99.3% | 93.0% | 96.0% | 1.2% |

The case-only fix clears all 40 mixed-case benign probes. L3's preserved-form
fallback recovers 84 target names; the full pipeline still catches 360/400
core attacks. All 40 multi-character sequence attacks remain undetected.
Four Japanese mixed-script names remain false positives.

## Limits and open report details

These checks cover the local demo and the exercised admin/extension flows,
not every website or browser release. Arbitrary DOM mutations, iframe and
image text, and pages exceeding the current 200-candidate scan cap were
not part of this native browser test. LLM accuracy was not benchmarked;
its model identifier is not an immutable provider revision. There is no
latency/scalability claim. Submission date, final reviewed commit, team
contributions, source verification and course-specific AI disclosure remain
red in the report where unresolved.
