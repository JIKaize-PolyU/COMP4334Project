"""Runtime configuration for the detector, service, and CLI.

Values can be overridden with environment variables prefixed ``UD_``
(e.g. ``UD_LLM_MODEL=deepseek-v4.1-flash``). Paths default to the repository ``data/``
directory so a fresh checkout works without any configuration.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root: src/unicode_detector/core/config.py -> parents[3]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    """Application settings shared by every entry point."""

    model_config = SettingsConfigDict(
        env_prefix="UD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Data locations -------------------------------------------------
    data_dir: Path = DEFAULT_DATA_DIR
    confusables_file: str = "confusables.txt"
    scripts_file: str = "Scripts.txt"
    watchlist_file: str = "watchlist/trusted_names.csv"
    rules_file: str = "watchlist/regex_rules.json"

    # --- Manual LLM review (OpenCode Go) --------------------------------
    # Deliberately NOT part of the automatic pipeline: the review runs only
    # when a user clicks "Ask LLM" on a highlighted string.
    llm_api_key: str = ""  # injected locally via .env, never committed
    llm_base_url: str = "https://opencode.ai/zen/go/v1"
    llm_model: str = "deepseek-v4.1-flash"
    llm_timeout_seconds: float = 30.0

    @property
    def llm_configured(self) -> bool:
        """True when an API key is available for the manual LLM review."""
        return bool(self.llm_api_key.strip())

    @property
    def unicode_dir(self) -> Path:
        """Directory holding the pinned Unicode data files."""
        return self.data_dir / "unicode"

    @property
    def confusables_path(self) -> Path:
        return self.unicode_dir / self.confusables_file

    @property
    def scripts_path(self) -> Path:
        return self.unicode_dir / self.scripts_file

    @property
    def watchlist_path(self) -> Path:
        return self.data_dir / self.watchlist_file

    @property
    def rules_path(self) -> Path:
        return self.data_dir / self.rules_file

    def unicode_version(self) -> str:
        """Return the pinned Unicode data version recorded at download time."""
        version_file = self.unicode_dir / "VERSION"
        if version_file.exists():
            return version_file.read_text(encoding="utf-8").strip()
        return "unknown"
