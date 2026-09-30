"""Shared pytest fixtures.

Fixtures load the real pinned Unicode data files (so tests exercise the
same mappings as production) but redirect all writable stores (watchlist,
regex rules) to a temporary directory so tests never mutate seed data.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from unicode_detector.core.config import PROJECT_ROOT, Settings
from unicode_detector.core.unicode_data import UnicodeData
from unicode_detector.pipeline.factory import create_default_pipeline


@pytest.fixture(scope="session")
def unicode_data() -> UnicodeData:
    """Session-scoped UnicodeData over the pinned repository data files."""
    data = UnicodeData(PROJECT_ROOT / "data" / "unicode")
    data.load()
    return data


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    """Settings with writable stores redirected to a temp directory."""
    watchlist_tmp = tmp_path / "watchlist"
    watchlist_tmp.mkdir(parents=True, exist_ok=True)
    shutil.copy(
        PROJECT_ROOT / "data" / "watchlist" / "trusted_names.csv",
        watchlist_tmp / "trusted_names.csv",
    )
    seed_rules = PROJECT_ROOT / "data" / "watchlist" / "regex_rules.json"
    if seed_rules.exists():
        shutil.copy(seed_rules, watchlist_tmp / "regex_rules.json")
    return Settings(
        data_dir=PROJECT_ROOT / "data",
        watchlist_file=str(watchlist_tmp / "trusted_names.csv"),
        rules_file=str(watchlist_tmp / "regex_rules.json"),
        # Deterministic regardless of any local .env: tests never carry a key.
        llm_api_key="",
    )


@pytest.fixture()
def pipeline(settings: Settings):
    """Fully wired default pipeline backed by temporary writable stores."""
    return create_default_pipeline(settings)
