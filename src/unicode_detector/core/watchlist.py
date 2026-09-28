"""Trusted-name watchlist: storage, CRUD, and skeleton indexing.

The watchlist holds names an attacker may imitate (seeded from public
top-domain rankings plus the synthetic brands used by the demo site).
A skeleton index maps each trusted name's skeleton back to the name, so a
skeleton match is an O(1) dictionary lookup at detection time.
"""

from __future__ import annotations

import csv
import logging
import threading
from pathlib import Path

from pydantic import BaseModel

logger = logging.getLogger(__name__)


class WatchlistEntry(BaseModel):
    """One trusted name and its provenance."""

    name: str
    source: str = "manual"  # e.g. "top-domain-rankings", "synthetic-brand"


class Watchlist:
    """Thread-safe watchlist with a skeleton index for fast matching."""

    def __init__(self, path: Path, skeleton_fn) -> None:
        self._path = path
        self._skeleton_fn = skeleton_fn
        self._entries: list[WatchlistEntry] = []
        self._skeleton_index: dict[str, str] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def load(self) -> None:
        """Load entries from CSV; missing file starts an empty list."""
        entries: list[WatchlistEntry] = []
        if self._path.exists():
            with self._path.open("r", encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle):
                    name = (row.get("name") or "").strip()
                    if name:
                        entries.append(
                            WatchlistEntry(name=name, source=row.get("source", "manual"))
                        )
        with self._lock:
            self._entries = entries
            self._rebuild_index()
        logger.info("Watchlist loaded: %d trusted names", len(entries))

    def save(self) -> None:
        """Persist entries back to CSV."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            snapshot = list(self._entries)
        with self._path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["name", "source"])
            for entry in snapshot:
                writer.writerow([entry.name, entry.source])

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def entries(self) -> list[WatchlistEntry]:
        with self._lock:
            return list(self._entries)

    def add(self, name: str, source: str = "manual") -> bool:
        """Add a trusted name; returns False if it already exists."""
        name = name.strip()
        if not name:
            raise ValueError("watchlist name must not be empty")
        with self._lock:
            if any(entry.name == name for entry in self._entries):
                return False
            self._entries.append(WatchlistEntry(name=name, source=source))
            self._rebuild_index()
        self.save()
        return True

    def remove(self, name: str) -> bool:
        """Remove a trusted name; returns False if it was not present."""
        with self._lock:
            before = len(self._entries)
            self._entries = [entry for entry in self._entries if entry.name != name]
            changed = len(self._entries) != before
            if changed:
                self._rebuild_index()
        if changed:
            self.save()
        return changed

    # ------------------------------------------------------------------
    # Matching
    # ------------------------------------------------------------------
    def match_skeleton(self, skeleton: str) -> str | None:
        """Return the trusted name whose skeleton equals ``skeleton``."""
        with self._lock:
            return self._skeleton_index.get(skeleton)

    def _rebuild_index(self) -> None:
        """Recompute skeleton -> trusted-name mapping (first entry wins)."""
        index: dict[str, str] = {}
        for entry in self._entries:
            skeleton = self._skeleton_fn(entry.name)
            index.setdefault(skeleton, entry.name)
        self._skeleton_index = index
