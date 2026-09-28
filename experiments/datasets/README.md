# Dataset: homoglyph_dataset.csv

Labeled evaluation dataset for the Unicode homoglyph detector, generated
deterministically by `generator.py` (seed = 42).

## Schema

| Column | Meaning |
| --- | --- |
| `id` | Row number (stable within a generated file) |
| `text` | The string to analyze |
| `label` | `attack` or `benign` |
| `attack_type` | For attacks: `latin_cyrillic`, `latin_greek`, `same_script`, `mixed_multi`, `multi_char_sequence` (e.g. rn for m), or `unmapped_cross_script` |
| `num_substitutions` | Number of characters replaced by confusables (0 for benign) |
| `base_name` | Trusted name the attack imitates (empty for benign) |

## Composition (seed 42)

- 400 attack samples over the trusted-name watchlist: 320 skeleton-preserving
  confusable substitutions (1-3 characters), 40 multi-char sequence attacks
  that break skeletons by design, and 40 unmapped cross-script attacks that
  only script mixing can catch.
- 300 benign samples: legitimate multilingual names (Han, Kana, Hangul,
  Cyrillic-only, Greek, accented Latin) and ASCII names with hyphens or
  digits that do not collide with any trusted-name skeleton.

## Regenerate

```bash
python -m experiments.datasets.generator
```

Label hygiene rules enforced by the generator:

- An attack keeps its label only if its skeleton still equals its base
  trusted name (otherwise it is not a real homoglyph attack).
- A benign candidate is dropped if its normalized skeleton collides with
  any trusted-name skeleton (that would be a genuine attack).
