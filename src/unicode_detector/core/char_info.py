"""Per-character metadata helpers used by pipeline stages and explainability.

Each character is described by its code point, official Unicode name,
general category, and script, so warnings can point to the exact character
that fired a rule (a Proposal requirement).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

# General categories that are invisible or visually ambiguous when rendered.
# Cf: format controls (zero-width joiners, bidi overrides); Zl/Zp: line and
# paragraph separators; Zs other than plain space: look-alike spaces such as
# NO-BREAK SPACE that can pad a spoofed name.
_SUSPICIOUS_CATEGORIES = frozenset({"Cf", "Zl", "Zp"})
_SPACE_LIKE_CATEGORY = "Zs"


@dataclass(frozen=True)
class CharInfo:
    """Description of one character in an analyzed string."""

    index: int
    char: str
    code_point: str  # e.g. "U+0430"
    name: str  # official Unicode name, e.g. "CYRILLIC SMALL LETTER A"
    category: str  # general category, e.g. "Ll"
    script: str  # Unicode Script property value
    is_ascii: bool
    is_invisible: bool


def describe_characters(text: str, script_lookup) -> list[CharInfo]:
    """Build a :class:`CharInfo` for every character of ``text``.

    Args:
        text: The string being analyzed (typically the normalized form).
        script_lookup: Callable mapping a character to its script name
            (``UnicodeData.script_of``).
    """
    infos: list[CharInfo] = []
    for index, char in enumerate(text):
        category = unicodedata.category(char)
        is_invisible = category in _SUSPICIOUS_CATEGORIES or (
            category == _SPACE_LIKE_CATEGORY and char != " "
        )
        infos.append(
            CharInfo(
                index=index,
                char=char,
                code_point=f"U+{ord(char):04X}",
                name=unicodedata.name(char, "<unnamed>"),
                category=category,
                script=script_lookup(char),
                is_ascii=ord(char) < 128,
                is_invisible=is_invisible,
            )
        )
    return infos
