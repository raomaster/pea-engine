"""
Typed exception hierarchy for PEA Engine.

Design:
    Every exception inherits from :class:`PeaError`, enabling
    broad ``except PeaError`` catches while allowing fine-grained
    handling via specific subclasses.

Standards:
    OWASP ASVS V7.1  — Structured error handling
    NIST SI-11        — Error handling controls
    CWE-755           — Improper handling of exceptional conditions
"""

from __future__ import annotations


class PeaError(Exception):
    """Base exception for all PEA Engine errors."""

    def __init__(self, message: str, *, details: str = "") -> None:
        self.details = details
        super().__init__(message)


# ── Configuration ────────────────────────────────────────────────────

class ConfigError(PeaError):
    """Raised when configuration is invalid or missing."""


class SecretValidationError(ConfigError):
    """Raised when a secret looks like a placeholder or is empty."""


# ── Input Validation ─────────────────────────────────────────────────

class ValidationError(PeaError):
    """Raised when user input fails validation."""


class GoalValidationError(ValidationError):
    """Raised when the --goal value is invalid."""


class PathValidationError(ValidationError):
    """Raised when the --path value is invalid."""


# ── Codex / Subprocess ───────────────────────────────────────────────

class CodexError(PeaError):
    """Base for errors related to Codex CLI invocation."""


class CodexNotFoundError(CodexError):
    """Raised when ``npx``/``codex`` cannot be found on PATH."""


class CodexTimeoutError(CodexError):
    """Raised when a Codex CLI call exceeds the timeout."""

    def __init__(self, message: str, *, timeout: int, attempt: int = 1) -> None:
        self.timeout = timeout
        self.attempt = attempt
        super().__init__(message)


class CodexExecutionError(CodexError):
    """Raised when Codex CLI returns a non-zero exit code."""

    def __init__(
        self,
        message: str,
        *,
        returncode: int,
        stderr: str = "",
    ) -> None:
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(message)


# ── Cache ────────────────────────────────────────────────────────────

class CacheError(PeaError):
    """Raised on cache I/O failures."""


# ── Pipeline ─────────────────────────────────────────────────────────

class PipelineError(PeaError):
    """Raised when the pipeline orchestration fails."""


class PipelineAbortedError(PipelineError):
    """Raised when the pipeline is aborted due to a stage failure."""

    def __init__(self, message: str, *, stage: str) -> None:
        self.stage = stage
        super().__init__(message)


# ── Policy ───────────────────────────────────────────────────────────

class PolicyError(PeaError):
    """Raised on security policy loading/validation failures."""
