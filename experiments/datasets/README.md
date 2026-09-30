# Datasets

Two labeled evaluation files, both generated deterministically by
`generator.py`. Hand edits are forbidden; regenerate instead.

| File | Seed | Rows | Purpose |
| --- | --- | --- | --- |
| `homoglyph_dataset.csv` | 42 | 700 | Core dataset promised in the Proposal; headline method comparison |
| `stage_suite.csv` | 43 | 210 | Stage-coverage suite: attack families aimed at L1 and L4, plus an L1 false-positive probe |

The suite uses its own RNG stream, so adding it left the core dataset
unchanged (enforced by `tests/unit/test_experiments.py`).

## Schema (shared)

| Column | Meaning |
| --- | --- |
| `id` | Row number (stable within a generated file) |
| `text` | The string to analyze |
| `label` | `attack` or `benign` |
| `attack_type` | Attack family (see below); empty for benign |
| `num_substitutions` | Number of characters replaced (0 for benign and blocklist lures) |
| `base_name` | Trusted name the attack imitates (empty for benign and blocklist lures) |

## Core dataset composition (seed 42)

- 400 attack samples over the trusted-name watchlist: 320 skeleton-preserving
  confusable substitutions (1-3 characters; families `latin_cyrillic`,
  `latin_greek`, `mixed_multi`, `same_script`), 40 `multi_char_sequence`
  attacks (e.g. rn for m) that break skeletons by design, and 40
  `unmapped_cross_script` attacks that only script mixing can catch.
- 300 benign samples: legitimate multilingual names (Han, Kana, Hangul,
  Cyrillic-only, Greek, accented Latin) and ASCII names with hyphens or
  digits that do not collide with any trusted-name skeleton.

## Stage-coverage suite composition (seed 43)

| Family | Rows | Construction |
| --- | --- | --- |
| `invisible_insertion` | 40 | One format character (ZWSP, ZWNJ, ZWJ, WORD JOINER, SOFT HYPHEN, BOM) inserted inside a trusted name |
| `compatibility_form` | 40 | 1-3 letters replaced by fullwidth or mathematical alphanumerics; NFKC folds each back to the trusted name |
| `punycode_alabel` | 40 | Cyrillic/Greek spoof encoded as the `xn--` A-label a browser emits, bare or as a URL |
| `blocklist_literal` | 30 | Lure addresses covered by the seed blocklist rules, bare or as a URL |
| `blocklist_spaced` | 20 | The same lures posted with spacing obfuscation (`a a t t a c k e r . c o m`) |
| benign (mixed case) | 40 | Legitimate names in mixed case (`Cloudflare.com`, `ZephyrWillow`), a probe for L1 false positives |

Blocklist samples are derived from the seed rules themselves, so their
detection rate verifies the mechanism (incl. the whitespace-stripped
pass); it says nothing about lures no rule covers.

## Regenerate

```bash
python -m experiments.datasets.generator
```

Label hygiene rules enforced by the generator:

- An attack keeps its label only if its skeleton still equals its base
  trusted name (otherwise it is not a real homoglyph attack); punycode
  samples are checked on the decoded form the victim sees.
- A benign candidate is dropped if its normalized skeleton collides with
  any trusted-name skeleton (that would be a genuine attack).
- Compatibility-form samples must fold back to exactly their base name;
  blocklist samples must match a seed rule.
