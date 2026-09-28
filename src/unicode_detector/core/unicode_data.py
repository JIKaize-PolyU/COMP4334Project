"""Loading and querying official Unicode security data files.

Two files are used, downloaded by ``scripts/fetch_unicode_data.sh`` and
pinned to a specific Unicode version (recorded in ``data/unicode/VERSION``):

- ``confusables.txt`` -- UTS #39 confusable character mappings, used to
  build *skeletons* for visual comparison.
- ``Scripts.txt`` -- the Unicode Script property, used for script-mixing
  analysis.

The skeleton construction follows the UTS #39 intent (map every character
through the confusables table until a fixed point) in a simplified,
course-project form; this is documented in ``docs/ARCHITECTURE.md``.
"""

from __future__ import annotations

import logging
from bisect import bisect_right
from pathlib import Path

logger = logging.getLogger(__name__)

# Scripts that carry no language identity for script-mixing purposes.
NEUTRAL_SCRIPTS = frozenset({"Common", "Inherited"})


class UnicodeData:
    """In-memory view over confusables.txt and Scripts.txt.

    Both lookups are O(log n) or O(1) after a one-time parse, so analysis
    of a single string is dominated by the linear scan over its characters.
    """

    def __init__(self, unicode_dir: Path) -> None:
        self._unicode_dir = unicode_dir
        self._confusables: dict[int, str] = {}
        # Parallel arrays for binary search: range starts / ends / script names.
        self._range_starts: list[int] = []
        self._range_ends: list[int] = []
        self._range_scripts: list[str] = []
        self._loaded = False

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load(self) -> None:
        """Parse both data files; must be called once before querying."""
        self._confusables = self._parse_confusables(self._unicode_dir / "confusables.txt")
        self._load_scripts(self._unicode_dir / "Scripts.txt")
        self._loaded = True
        logger.info(
            "Unicode data loaded: %d confusable mappings, %d script ranges",
            len(self._confusables),
            len(self._range_starts),
        )

    @staticmethod
    def _parse_confusables(path: Path) -> dict[int, str]:
        """Parse confusables.txt into a source-code-point -> replacement map.

        Only single-code-point targets are kept (UTS #39 table classes SL and
        SA). Multi-code-point mappings (ML/MA, e.g. ``m`` -> ``rn``) are
        excluded: they would expand ASCII text during skeleton construction
        and break symmetry with trusted-name skeletons. The file is ordered
        so that the first mapping for a source character is the preferred
        one; later duplicates are ignored.
        """
        mapping: dict[int, str] = {}
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                fields = [field.strip() for field in line.split(";")]
                if len(fields) < 2 or not fields[0] or not fields[1]:
                    continue
                target_points = fields[1].split()
                if len(target_points) != 1:  # skip ML/MA multi-char mappings
                    continue
                source = int(fields[0], 16)
                target = chr(int(target_points[0], 16))
                if source not in mapping:  # first mapping wins
                    mapping[source] = target
        return mapping

    def _load_scripts(self, path: Path) -> None:
        """Parse Scripts.txt into sorted parallel arrays for binary search."""
        ranges: list[tuple[int, int, str]] = []
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                fields = [field.strip() for field in line.split(";")]
                if len(fields) < 2:
                    continue
                span, script = fields[0], fields[1]
                if ".." in span:
                    start_s, end_s = span.split("..", 1)
                else:
                    start_s = end_s = span
                ranges.append((int(start_s, 16), int(end_s, 16), script))
        ranges.sort(key=lambda item: item[0])
        self._range_starts = [r[0] for r in ranges]
        self._range_ends = [r[1] for r in ranges]
        self._range_scripts = [r[2] for r in ranges]

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def script_of(self, char: str) -> str:
        """Return the Unicode Script property value for a single character."""
        code_point = ord(char)
        index = bisect_right(self._range_starts, code_point) - 1
        if index >= 0 and code_point <= self._range_ends[index]:
            return self._range_scripts[index]
        return "Unknown"

    def confusable_target(self, char: str) -> str | None:
        """Return the preferred confusable replacement for a character."""
        return self._confusables.get(ord(char))

    def skeleton(self, text: str, max_passes: int = 4) -> str:
        """Build a confusable skeleton for visual comparison.

        Every character with a confusables entry is replaced; the pass is
        repeated until a fixed point is reached (replacements may themselves
        be confusable). Bounded by ``max_passes`` to guarantee termination.
        """
        current = text
        for _ in range(max_passes):
            mapped = "".join(self._confusables.get(ord(ch), ch) for ch in current)
            if mapped == current:
                break
            current = mapped
        return current

    def remapped_positions(self, original: str) -> list[int]:
        """Return offsets of characters that a single skeleton pass remaps."""
        return [
            index
            for index, char in enumerate(original)
            if ord(char) in self._confusables and self._confusables[ord(char)] != char
        ]

    def distinct_scripts(self, text: str) -> list[str]:
        """Return sorted non-neutral scripts present in ``text``.

        Characters whose script is Common or Inherited (digits, punctuation,
        combining marks) do not count as a distinct language script, per
        UTS #39 script-mixing guidance.
        """
        scripts = {
            self.script_of(char) for char in text if not char.isspace()
        } - NEUTRAL_SCRIPTS
        scripts.discard("Unknown")
        return sorted(scripts)
