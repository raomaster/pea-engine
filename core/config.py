"""
Centralised configuration — loads ``.env``, validates, provides typed defaults.

Implements 12-Factor App config: everything from environment variables,
with validation via pydantic-settings.

Standards:
    OWASP ASVS V6.4   — Secret management
    NIST SC-12         — Cryptographic key management
    12-Factor App      — Config from environment
    CWE-798            — Use of hardcoded credentials (prevented)
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .exceptions import SecretValidationError

# ── Placeholder patterns for secrets ────────────────────────────────
_PLACEHOLDER_RE = re.compile(
    r"^(sk-your-|sk-asd|your[-_]|CHANGE[-_]ME|placeholder|xxx|test)",
    re.IGNORECASE,
)


class PeaSettings(BaseSettings):
    """Typed, validated configuration for PEA Engine.

    Values are loaded in priority order:
        1. Explicit constructor kwargs
        2. Environment variables
        3. ``.env`` file (via python-dotenv)
        4. Field defaults
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PEA_",
        extra="ignore",
    )

    # ── Codex / LLM ─────────────────────────────────────────────────
    codex_timeout: int = 300
    codex_retries: int = 1
    codex_backoff_base: float = 2.0
    codex_backoff_max: float = 60.0
    max_prompt_length: int = 50_000

    # ── Rate limiting (OWASP LLM10:2025) ────────────────────────────
    max_retries_per_run: int = 5
    max_stages_per_run: int = 10

    # ── Cache ────────────────────────────────────────────────────────
    cache_dir: Optional[str] = None

    # ── Logging (NIST AU-3) ─────────────────────────────────────────
    log_level: str = "INFO"
    log_format: str = "%(asctime)s [%(levelname)s] %(name)s (%(run_id)s) %(message)s"

    # ── Policies ─────────────────────────────────────────────────────
    policies_dir: str = str(Path(__file__).resolve().parent.parent / "policies")
    enable_policies: bool = True
    strict_mode: bool = False

    # ── Validation ───────────────────────────────────────────────────
    max_goal_length: int = 2000
    min_goal_length: int = 3

    @field_validator("codex_timeout")
    @classmethod
    def _timeout_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("codex_timeout must be > 0")
        return v

    @field_validator("codex_retries")
    @classmethod
    def _retries_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("codex_retries must be >= 0")
        return v

    @field_validator("log_level")
    @classmethod
    def _log_level_valid(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in valid:
            raise ValueError(f"log_level must be one of {valid}")
        return v.upper()


def validate_secret(value: str, name: str = "secret") -> None:
    """Raise :class:`SecretValidationError` if *value* looks like a placeholder.

    Standards:
        OWASP ASVS V6.4 — No hardcoded or placeholder credentials
        CWE-798          — Use of hardcoded credentials
    """
    if not value or not value.strip():
        raise SecretValidationError(
            f"{name} is empty or blank",
            details=f"Set {name} in .env or as environment variable.",
        )
    if _PLACEHOLDER_RE.match(value.strip()):
        raise SecretValidationError(
            f"{name} appears to be a placeholder: '{value[:20]}…'",
            details=f"Replace {name} with a real credential.",
        )


# ── Singleton-ish loader ─────────────────────────────────────────────

_settings: Optional[PeaSettings] = None


def get_settings(**overrides: object) -> PeaSettings:
    """Return the global :class:`PeaSettings`, creating it on first call.

    Keyword arguments override environment / .env values.
    """
    global _settings  # noqa: PLW0603
    if _settings is None or overrides:
        _settings = PeaSettings(**overrides)  # type: ignore[arg-type]
    return _settings
