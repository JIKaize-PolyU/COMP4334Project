"""User-defined regex rules: storage, validation, and matching.

Users can register their own detection patterns (a Proposal requirement).
Rules live in a JSON file so both the admin page and the CLI can manage
them while the service is running. Matching uses the third-party ``regex``
module for full Unicode property support.
"""

from __future__ import annotations

import itertools
import logging
import threading
from pathlib import Path

import regex
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class RegexRule(BaseModel):
    """One user-defined detection rule."""

    id: int
    pattern: str
    description: str = ""
    enabled: bool = True


class RuleMatch(BaseModel):
    """A fired rule plus the character offsets it matched."""

    rule: RegexRule
    positions: list[int] = Field(default_factory=list)


class RegexRuleStore:
    """Thread-safe JSON-backed store for user regex rules."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._rules: list[RegexRule] = []
        self._lock = threading.Lock()
        self._id_counter = itertools.count(1)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def load(self) -> None:
        """Load rules from JSON; missing file starts an empty store."""
        rules: list[RegexRule] = []
        if self._path.exists():
            payload = RegexRuleFile.model_validate_json(
                self._path.read_text(encoding="utf-8")
            )
            rules = payload.rules
        with self._lock:
            self._rules = rules
            max_id = max((rule.id for rule in rules), default=0)
            self._id_counter = itertools.count(max_id + 1)
        logger.info("Regex rules loaded: %d entries", len(rules))

    def save(self) -> None:
        """Persist rules back to JSON."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            payload = RegexRuleFile(rules=list(self._rules))
        self._path.write_text(
            payload.model_dump_json(indent=2), encoding="utf-8"
        )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def rules(self) -> list[RegexRule]:
        with self._lock:
            return list(self._rules)

    def add(self, pattern: str, description: str = "") -> RegexRule:
        """Validate, store, and return a new rule.

        Raises:
            ValueError: if the pattern does not compile.
        """
        try:
            regex.compile(pattern)
        except regex.error as exc:
            raise ValueError(f"invalid regex pattern: {exc}") from exc
        with self._lock:
            rule = RegexRule(
                id=next(self._id_counter), pattern=pattern, description=description
            )
            self._rules.append(rule)
        self.save()
        return rule

    def remove(self, rule_id: int) -> bool:
        with self._lock:
            before = len(self._rules)
            self._rules = [rule for rule in self._rules if rule.id != rule_id]
            changed = len(self._rules) != before
        if changed:
            self.save()
        return changed

    def set_enabled(self, rule_id: int, enabled: bool) -> bool:
        found = False
        with self._lock:
            for rule in self._rules:
                if rule.id == rule_id:
                    rule.enabled = enabled
                    found = True
                    break
        if found:
            self.save()  # save() takes the lock itself; call it unlocked
        return found

    # ------------------------------------------------------------------
    # Matching
    # ------------------------------------------------------------------
    def find_matches(self, text: str) -> list[RuleMatch]:
        """Return every enabled rule that matches ``text`` with offsets."""
        matches: list[RuleMatch] = []
        for rule in self.rules():
            if not rule.enabled:
                continue
            try:
                hits = list(regex.finditer(rule.pattern, text))
            except regex.error:
                logger.warning("Skipping broken stored rule %d", rule.id)
                continue
            if hits:
                positions = [index for hit in hits for index in range(*hit.span())]
                matches.append(RuleMatch(rule=rule, positions=sorted(set(positions))))
        return matches


class RegexRuleFile(BaseModel):
    """On-disk JSON schema for the rules file."""

    rules: list[RegexRule] = Field(default_factory=list)
