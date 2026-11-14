"""Controlled dataset generator for the evaluation experiments.

Produces two labeled CSV files.

The **core dataset** (``homoglyph_dataset.csv``, roughly 700 strings):

- **Attack samples** (~400): trusted names with 1-3 characters replaced by
  UTS #39 confusables, spanning Cyrillic/Greek/other cross-script and
  same-script substitutions. Every attack keeps enough metadata
  (substitution count, attack type, base name) for grouped analysis.
- **Benign samples** (~300): legitimate multilingual names (Han, Kana,
  Hangul, Cyrillic-only, accented Latin) plus plain/hyphenated/numeric
  ASCII names that a naive non-ASCII filter would either mishandle or
  correctly pass.

The **stage-coverage suite** (``stage_suite.csv``) supplements the core
dataset with attack families aimed at the stages the core families never
exercise -- L1 (invisible characters, compatibility forms, punycode
A-labels) and L4 (blocklist lures, incl. spacing obfuscation) -- plus a
mixed-case benign probe for L1's false-positive side. It uses its own RNG
so the core dataset stays byte-identical.

Both generators are deterministic (fixed seed) so results are reproducible.
"""

from __future__ import annotations

import csv
import random
import unicodedata
from pathlib import Path

from unicode_detector.core.config import PROJECT_ROOT, Settings
from unicode_detector.core.idna import decode_domain
from unicode_detector.core.rules import RegexRuleStore
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.core.watchlist import Watchlist

SEED = 42

ATTACK_TARGET = 320  # skeleton-preserving confusable substitutions
MULTI_CHAR_TARGET = 40  # multi-char sequences (rn for m); break skeletons
UNMAPPED_TARGET = 40  # cross-script chars with no confusables entry
BENIGN_TARGET = 300

#: CSV schema shared by the core dataset and the stage-coverage suite.
FIELDNAMES = ["id", "text", "label", "attack_type", "num_substitutions", "base_name"]

# --- Benign multilingual source material (curated, label = benign) ------
_HAN_NAMES = [
    "北京大学", "清华大学", "香港理工大学", "复旦大学", "交通大学",
    "张伟", "王芳", "李娜", "刘洋", "陈杰",
    "中国银行", "工商银行", "招商银行", "华为技术", "腾讯科技",
    "阿里巴巴集团", "百度在线", "京东商城", "字节跳动", "网易公司",
    "浙江大学", "南京大学", "武汉大学", "中山大学", "同济大学",
    "建设银行", "农业银行", "交通银行", "中国移动", "中国联通",
    "新浪网", "搜狐网", "携程旅行", "美团点评", "滴滴出行",
    "黄晓明", "林志玲", "周杰伦", "王菲", "刘德华",
    "知乎社区", "哔哩哔哩", "小米科技", "联想集团", "海尔电器",
    "格力电器", "比亚迪汽车", "宁德时代", "顺丰速运", "中通快递",
]
_KANA_NAMES = [
    "さくら銀行", "みずほ", "ゆうちょ", "ソフトバンク", "トヨタ自動車",
    "にほんご", "おおさか", "きょうと", "ヤマハ", "カシオ",
    "パナソニック", "ニコン", "キャノン", "ホンダ", "スズキ",
    "あおぞら", "りそな", "セブン銀行", "じぶん銀行", "イオン",
    "ユニクロ", "無印良品", "資生堂", "花王", "キリン",
    "アサヒ", "サントリー", "ファナック", "コマツ", "クボタ",
]
_HANGUL_NAMES = [
    "삼성전자", "한국은행", "서울대학교", "김민수", "이영희",
    "네이버", "카카오", "현대자동차", "기아", "대한항공",
    "아시아나", "우리은행", "신한은행", "국민은행", "하나은행",
    "부산대학교", "연세대학교", "고려대학교", "포스코", "엘지전자",
]
_CYRILLIC_WORDS = [
    "пример", "москва", "сбербанк", "яндекс", "вконтакте",
    "университет", "библиотека", "телеграм", "почта", "газета",
    "магазин", "школа", "город", "река", "зима",
    "лето", "книга", "работа", "семья", "друг",
    "компания", "программа", "система", "сервис", "портал",
]
_GREEK_WORDS = [
    "αθηνα", "ελλαδα", "σχολη", "βιβλιο", "πολιτικη",
    "θεσσαλονικη", "οικονομια", "τεχνολογια", "πανεπιστημιο", "αγορα",
]
_ACCENTED_LATIN = [
    "café.example", "naïve.example", "résumé.example", "señor.example",
    "münchen.example", "zürich.example", "françois.example", "søren.example",
    "ångström.example", "beyoğlu.example", "garçon.example", "crème.example",
    "señora.example", "niño.example", "álvaro.example", "andrä.example",
    "voilà.example", "touché.example", "fiancé.example", "cliché.example",
    "déjà-vu.example", "façade.example", "protégé.example", "émigré.example",
    "kraków.example", "gdańsk.example", "malmö.example", "göteborg.example",
    "espoo.example", "jyväskylä.example", "tromsø.example", "reykjavík.example",
]

# ASCII names that must NOT collide with the watchlist; they test hyphen,
# digit, and multi-label handling of every method.
_ASCII_BENIGN_TEMPLATES = [
    "my-{word}.example", "{word}-shop.example", "{word}2026.example",
    "team-{word}.example", "{word}.app", "get{word}.example",
    "{word}-hq.example", "{word}88.example", "{word}-blog.example",
    "the{word}co.example",
]
_ASCII_WORDS = [
    "falcon", "harbor", "meadow", "quartz", "willow", "ember", "cobalt",
    "maple", "summit", "pioneer", "rocket", "velvet", "anchor", "breeze",
    "cinder", "delta", "eclipse", "fjord", "glacier", "helix",
    "ironwood", "juniper", "kestrel", "lagoon", "meridian", "northstar",
    "onyx", "prairie", "ridge", "sable", "tundra", "upland",
    "vortex", "westfield", "yonder", "zephyr", "aurora", "basalt",
    "cascade", "driftwood",
]


def _script_of(unicode_data: UnicodeData, char: str) -> str:
    return unicode_data.script_of(char)


def _build_substitution_table(
    unicode_data: UnicodeData,
) -> dict[str, list[str]]:
    """Map each lowercase ASCII letter to its single-char confusable sources."""
    table: dict[str, list[str]] = {}
    # Scan the Latin-1 Supplement through Cyrillic/Greek blocks plus a few
    # ASCII look-alikes; the confusables map decides what qualifies.
    candidates = [chr(cp) for cp in range(0x20, 0x052F)] + [
        chr(cp) for cp in range(0x2000, 0x206F)
    ]
    for char in candidates:
        target = unicode_data.confusable_target(char)
        if target and len(target) == 1 and target.isascii() and target.isalpha():
            table.setdefault(target, []).append(char)
    return table


def _build_sequence_table(settings: Settings) -> dict[str, list[str]]:
    """Map ASCII letters to multi-character confusable sequences (m -> rn).

    These ML/MA mappings are deliberately excluded from skeleton
    construction, so attacks built from them test the skeleton stage's
    known blind spot.
    """
    table: dict[str, list[str]] = {}
    with settings.confusables_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            fields = [field.strip() for field in line.split(";")]
            if len(fields) < 2 or not fields[0] or not fields[1]:
                continue
            target_points = fields[1].split()
            if len(target_points) < 2:
                continue
            source = chr(int(fields[0], 16))
            target = "".join(chr(int(cp, 16)) for cp in target_points)
            if source.isascii() and source.isalpha() and target.isascii() and target.isalpha():
                table.setdefault(source.casefold(), []).append(target)
    return table


# Cross-script characters with no single-char confusables entry; visually
# plausible to a hurried reader but invisible to the skeleton stage.
_UNMAPPED_LOOKALIKES = [
    "д", "ф", "я", "и", "ч", "ш", "ж", "ц",  # Cyrillic
    "ψ", "ω", "δ", "κ", "τ", "λ", "π",  # Greek
]


def _attack_type(unicode_data: UnicodeData, original: str, substituted: list[str]) -> str:
    """Classify an attack by the scripts of the substituted characters."""
    source_scripts = {_script_of(unicode_data, ch) for ch in substituted}
    source_scripts -= {"Common", "Inherited", "Unknown"}
    if not source_scripts:
        return "same_script"
    if source_scripts == {"Latin"}:
        return "same_script"
    if source_scripts == {"Cyrillic"}:
        return "latin_cyrillic"
    if source_scripts == {"Greek"}:
        return "latin_greek"
    return "mixed_multi"


def generate_dataset(output_path: Path | None = None) -> Path:
    """Generate the labeled dataset CSV and return its path."""
    settings = Settings()
    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()

    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()
    base_names = [entry.name for entry in watchlist.entries()]

    rng = random.Random(SEED)
    substitution_table = _build_substitution_table(unicode_data)

    rows: list[dict] = []
    seen_texts: set[str] = set()

    # ------------------------- attack samples -------------------------
    attacks_made = 0
    attempts = 0
    while attacks_made < ATTACK_TARGET and attempts < ATTACK_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        substitutable = [
            (i, ch)
            for i, ch in enumerate(base)
            if ch in substitution_table and substitution_table[ch]
        ]
        if not substitutable:
            continue
        count = min(len(substitutable), rng.choices([1, 2, 3], weights=[5, 3, 2])[0])
        chosen = rng.sample(substitutable, count)
        chars = list(base)
        substituted_chars = []
        for index, original in chosen:
            replacement = rng.choice(substitution_table[original])
            chars[index] = replacement
            substituted_chars.append(replacement)
        attack = "".join(chars)
        # The raw string must actually differ, and the attack must not equal
        # another watchlist entry verbatim.
        if attack == base or attack in seen_texts:
            continue
        if watchlist.match_skeleton(unicode_data.skeleton(attack)) != base:
            continue  # substitution broke the skeleton; skip for label hygiene
        seen_texts.add(attack)
        rows.append(
            {
                "text": attack,
                "label": "attack",
                "attack_type": _attack_type(unicode_data, base, substituted_chars),
                "num_substitutions": count,
                "base_name": base,
            }
        )
        attacks_made += 1

    # ------------- multi-char sequence attacks (m -> rn) ---------------
    # These break the skeleton (ML/MA mappings are excluded from skeleton
    # construction), so they test the detector's known blind spot.
    sequence_table = _build_sequence_table(settings)
    multi_made = 0
    attempts = 0
    while multi_made < MULTI_CHAR_TARGET and attempts < MULTI_CHAR_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        positions = [i for i, ch in enumerate(base) if ch in sequence_table]
        if not positions:
            continue
        index = rng.choice(positions)
        replacement = rng.choice(sequence_table[base[index]])
        attack = base[:index] + replacement + base[index + 1 :]
        if attack in seen_texts:
            continue
        seen_texts.add(attack)
        rows.append(
            {
                "text": attack,
                "label": "attack",
                "attack_type": "multi_char_sequence",
                "num_substitutions": 1,
                "base_name": base,
            }
        )
        multi_made += 1

    # ------------- unmapped cross-script attacks ------------------------
    # Substituted characters have no confusables entry, so the skeleton
    # stage cannot recover the base name; script mixing can still fire.
    unmapped_made = 0
    attempts = 0
    while unmapped_made < UNMAPPED_TARGET and attempts < UNMAPPED_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        positions = [i for i, ch in enumerate(base) if ch.isalpha() and ch.isascii()]
        if not positions:
            continue
        index = rng.choice(positions)
        attack = base[:index] + rng.choice(_UNMAPPED_LOOKALIKES) + base[index + 1 :]
        if attack in seen_texts:
            continue
        seen_texts.add(attack)
        rows.append(
            {
                "text": attack,
                "label": "attack",
                "attack_type": "unmapped_cross_script",
                "num_substitutions": 1,
                "base_name": base,
            }
        )
        unmapped_made += 1

    # ------------------------- benign samples -------------------------
    benign_pool: list[str] = []
    benign_pool.extend(_HAN_NAMES)
    benign_pool.extend(_KANA_NAMES)
    benign_pool.extend(_HANGUL_NAMES)
    benign_pool.extend(_CYRILLIC_WORDS)
    benign_pool.extend(_GREEK_WORDS)
    benign_pool.extend(_ACCENTED_LATIN)
    for template in _ASCII_BENIGN_TEMPLATES:
        for word in _ASCII_WORDS:
            benign_pool.append(template.format(word=word))

    rng.shuffle(benign_pool)
    watchlist_skeletons = {
        unicode_data.skeleton(entry.name) for entry in watchlist.entries()
    }
    benign_made = 0
    for candidate in benign_pool:
        if benign_made >= BENIGN_TARGET:
            break
        normalized = unicodedata.normalize("NFKC", candidate.casefold())
        # Exclude candidates that collide with a trusted-name skeleton:
        # those would be genuine attacks, mislabeled as benign.
        if unicode_data.skeleton(normalized) in watchlist_skeletons:
            continue
        if candidate in seen_texts:
            continue
        seen_texts.add(candidate)
        rows.append(
            {
                "text": candidate,
                "label": "benign",
                "attack_type": "",
                "num_substitutions": 0,
                "base_name": "",
            }
        )
        benign_made += 1

    rng.shuffle(rows)

    output_path = output_path or (
        PROJECT_ROOT / "experiments" / "datasets" / "homoglyph_dataset.csv"
    )
    return _write_rows(output_path, rows)


def _write_rows(output_path: Path, rows: list[dict]) -> Path:
    """Write labeled rows (ids assigned in order) with the shared schema."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        for index, row in enumerate(rows, start=1):
            writer.writerow({"id": index, **row})
    return output_path


# ======================================================================
# Stage-coverage suite (supplements the core dataset)
# ======================================================================

#: Independent RNG stream so the core dataset stays byte-identical.
STAGE_SUITE_SEED = SEED + 1

INVISIBLE_TARGET = 40
COMPAT_TARGET = 40
PUNYCODE_TARGET = 40
BLOCKLIST_LITERAL_TARGET = 30
BLOCKLIST_SPACED_TARGET = 20
CASE_PROBE_TARGET = 40

#: Format characters that render as nothing (all general category Cf).
_INVISIBLE_CHARS = ["\u200b", "\u200c", "\u200d", "\u2060", "\u00ad", "\ufeff"]

#: Code point of lowercase "a" in each compatibility alphabet; letters
#: a-z are contiguous in all four, and NFKC folds each back to ASCII.
_COMPAT_STYLES = {
    "fullwidth": 0xFF41,
    "math_bold": 0x1D41A,
    "math_sans_serif": 0x1D5BA,
    "math_monospace": 0x1D68A,
}

#: Paths appended to URL-form samples, as link targets arrive with paths.
_URL_PATHS = ["/", "/login", "/verify", "/claim", "/account"]


def _lure_domains() -> list[str]:
    """Concrete lure addresses covered by the seed blocklist rules.

    Mirrors the four rule families in ``data/watchlist/regex_rules.json``;
    the generator re-checks every sample against the live rule store, so a
    rule edit that stops covering a domain drops it instead of mislabeling.
    """
    domains = ["aattacker.com"]
    for sep1 in ("-", ""):
        for sep2 in ("-", ""):
            for tld in ("com", "net"):
                domains.append(f"free{sep1}gift{sep2}claim.{tld}")
                domains.append(f"login{sep1}secure{sep2}verify.{tld}")
    for sep in ("-", ""):
        for tld in ("com", "net", "io"):
            domains.append(f"wallet{sep}airdrop.{tld}")
    return domains


def _attack_row(text: str, attack_type: str, substitutions: int, base: str) -> dict:
    """Build one labeled attack row with the shared schema."""
    return {
        "text": text,
        "label": "attack",
        "attack_type": attack_type,
        "num_substitutions": substitutions,
        "base_name": base,
    }


def _nfkc_fold(text: str) -> str:
    """Apply the same canonicalization as the L1 stage (casefold + NFKC)."""
    return unicodedata.normalize("NFKC", text.casefold())


def _invisible_attacks(rng: random.Random, base_names: list[str]) -> list[dict]:
    """Insert one zero-width/format character inside a trusted name."""
    rows: list[dict] = []
    seen: set[str] = set()
    attempts = 0
    while len(rows) < INVISIBLE_TARGET and attempts < INVISIBLE_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        if len(base) < 3:
            continue
        index = rng.randrange(1, len(base))
        attack = base[:index] + rng.choice(_INVISIBLE_CHARS) + base[index:]
        if attack in seen:
            continue
        seen.add(attack)
        rows.append(_attack_row(attack, "invisible_insertion", 1, base))
    return rows


def _compat_attacks(rng: random.Random, base_names: list[str]) -> list[dict]:
    """Replace 1-3 letters with fullwidth or mathematical alphanumerics."""
    rows: list[dict] = []
    seen: set[str] = set()
    attempts = 0
    while len(rows) < COMPAT_TARGET and attempts < COMPAT_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        letters = [i for i, ch in enumerate(base) if "a" <= ch <= "z"]
        if not letters:
            continue
        count = min(len(letters), rng.choices([1, 2, 3], weights=[5, 3, 2])[0])
        start = _COMPAT_STYLES[rng.choice(sorted(_COMPAT_STYLES))]
        chars = list(base)
        for index in rng.sample(letters, count):
            chars[index] = chr(start + ord(chars[index]) - ord("a"))
        attack = "".join(chars)
        # Label hygiene: the variant must fold back to exactly the base name.
        if attack in seen or _nfkc_fold(attack) != base:
            continue
        seen.add(attack)
        rows.append(_attack_row(attack, "compatibility_form", count, base))
    return rows


def _punycode_attacks(
    rng: random.Random,
    base_names: list[str],
    unicode_data: UnicodeData,
    watchlist: Watchlist,
) -> list[dict]:
    """Encode cross-script spoofs as the punycode A-labels browsers emit."""
    table = {
        target: [
            ch for ch in sources
            if _script_of(unicode_data, ch) in {"Cyrillic", "Greek"}
        ]
        for target, sources in _build_substitution_table(unicode_data).items()
    }
    rows: list[dict] = []
    seen: set[str] = set()
    attempts = 0
    while len(rows) < PUNYCODE_TARGET and attempts < PUNYCODE_TARGET * 30:
        attempts += 1
        base = rng.choice(base_names)
        substitutable = [i for i, ch in enumerate(base) if table.get(ch)]
        if not substitutable:
            continue
        count = min(len(substitutable), rng.choices([1, 2], weights=[3, 2])[0])
        chars = list(base)
        for index in rng.sample(substitutable, count):
            chars[index] = rng.choice(table[chars[index]])
        try:
            a_label = "".join(chars).encode("idna").decode("ascii")
        except UnicodeError:
            continue
        if "xn--" not in a_label:
            continue
        text = a_label if rng.random() < 0.5 else f"https://{a_label}{rng.choice(_URL_PATHS)}"
        decoded = decode_domain(text)
        # Label hygiene: what the victim sees must still skeleton-match base.
        if decoded is None or text in seen:
            continue
        if watchlist.match_skeleton(unicode_data.skeleton(_nfkc_fold(decoded))) != base:
            continue
        seen.add(text)
        rows.append(_attack_row(text, "punycode_alabel", count, base))
    return rows


def _blocklist_attacks(rng: random.Random, rule_store: RegexRuleStore) -> list[dict]:
    """Literal and spaced-out forms of known-bad lure addresses."""
    domains = [d for d in _lure_domains() if rule_store.find_matches(d)]
    literal_pool = [d for d in domains] + [
        f"https://{d}{rng.choice(_URL_PATHS)}" for d in domains
    ]
    rng.shuffle(literal_pool)
    spaced_pool = [" ".join(d) for d in domains]
    rng.shuffle(spaced_pool)

    rows = [
        _attack_row(text, "blocklist_literal", 0, "")
        for text in literal_pool[:BLOCKLIST_LITERAL_TARGET]
    ]
    rows += [
        _attack_row(text, "blocklist_spaced", 0, "")
        for text in spaced_pool[:BLOCKLIST_SPACED_TARGET]
    ]
    return rows


def _case_probe_benign(rng: random.Random, base_names: list[str]) -> list[dict]:
    """Mixed-case renderings of legitimate names (L1 false-positive probe).

    ``PayPal.com`` is the real domain (DNS is case-insensitive) and
    ``JohnSmith``-style handles are ordinary usernames; neither is a spoof.
    """
    candidates: list[str] = []
    for base in base_names:
        label, _, rest = base.partition(".")
        if label.isalpha() and rest:
            candidates.append(f"{label.capitalize()}.{rest}")
    for first, second in zip(_ASCII_WORDS, reversed(_ASCII_WORDS)):
        candidates.append(first.capitalize() + second.capitalize())
    rng.shuffle(candidates)
    half = CASE_PROBE_TARGET // 2
    domains = [c for c in candidates if "." in c][:half]
    handles = [c for c in candidates if "." not in c][: CASE_PROBE_TARGET - half]
    return [
        {
            "text": text,
            "label": "benign",
            "attack_type": "",
            "num_substitutions": 0,
            "base_name": "",
        }
        for text in domains + handles
    ]


def generate_stage_suite(output_path: Path | None = None) -> Path:
    """Generate the stage-coverage suite CSV and return its path."""
    settings = Settings()
    unicode_data = UnicodeData(settings.unicode_dir)
    unicode_data.load()
    watchlist = Watchlist(settings.watchlist_path, unicode_data.skeleton)
    watchlist.load()
    rule_store = RegexRuleStore(settings.rules_path)
    rule_store.load()
    base_names = [entry.name for entry in watchlist.entries()]

    rng = random.Random(STAGE_SUITE_SEED)
    rows = _invisible_attacks(rng, base_names)
    rows += _compat_attacks(rng, base_names)
    rows += _punycode_attacks(rng, base_names, unicode_data, watchlist)
    rows += _blocklist_attacks(rng, rule_store)
    rows += _case_probe_benign(rng, base_names)

    output_path = output_path or (
        PROJECT_ROOT / "experiments" / "datasets" / "stage_suite.csv"
    )
    return _write_rows(output_path, rows)


if __name__ == "__main__":
    print(f"Dataset written to {generate_dataset()}")
    print(f"Stage suite written to {generate_stage_suite()}")
