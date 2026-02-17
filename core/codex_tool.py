"""
Codex CLI subprocess adapter — safe invocation (no ``shell=True``).

Resolves the ``npx`` binary path once via ``@lru_cache`` and reuses it
for every call, avoiding shell injection and reducing per-call overhead.

Standards:
    OWASP ASVS V5.3.8  — No shell=True (CWE-78)
    NIST SI-17          — Retry with exponential backoff + jitter
    CWE-400             — Timeout enforcement
"""

from __future__ import annotations

import hashlib
import logging
import random
import shutil
import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from .exceptions import CodexNotFoundError, CodexTimeoutError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CodexResult:
    """Structured result from a Codex CLI invocation."""

    stdout: str
    stderr: str
    returncode: int
    success: bool
    elapsed_seconds: float
    prompt_hash: str = ""


# ── Binary resolution (no global mutable state) ─────────────────────

@lru_cache(maxsize=1)
def _resolve_npx() -> str:
    """Return the absolute path to ``npx``, or raise.

    Uses ``@lru_cache`` instead of a mutable global variable,
    making this thread-safe and testable.
    """
    path = shutil.which("npx")
    if path is None:
        raise CodexNotFoundError(
            "npx not found on PATH.",
            details="Install Node.js and run: npm i -g @openai/codex",
        )
    return path


def _hash_prompt(prompt: str) -> str:
    """Return a short SHA-256 hex digest for cache keying."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _backoff_delay(attempt: int, base: float = 2.0, max_delay: float = 60.0) -> float:
    """Exponential backoff with full jitter (NIST SI-17).

    delay = random(0, min(max_delay, base * 2^attempt))
    """
    exp = min(max_delay, base * (2 ** attempt))
    return random.uniform(0, exp)  # noqa: S311


def run_codex(
    prompt: str,
    *,
    cwd: str = ".",
    timeout: int = 300,
    retries: int = 0,
    backoff_base: float = 2.0,
    backoff_max: float = 60.0,
    run_id: str = "",
) -> CodexResult:
    """Call ``npx codex exec <prompt>`` safely (no shell) and return a
    structured :class:`CodexResult`.

    Args:
        prompt: Natural-language instruction for Codex.
        cwd: Working directory for the subprocess.
        timeout: Max seconds before the process is killed.
        retries: Number of automatic retries on non-zero exit.
        backoff_base: Base for exponential backoff (seconds).
        backoff_max: Maximum backoff delay (seconds).
        run_id: Correlation ID for structured logging (NIST AU-3).

    Returns:
        A :class:`CodexResult` with stdout, stderr, exit code, timing,
        and a short hash of the prompt (useful for caching).

    Raises:
        CodexNotFoundError: If ``npx`` is not found on ``PATH``.
    """
    npx = _resolve_npx()
    cmd = [npx, "codex", "exec", prompt]
    prompt_hash = _hash_prompt(prompt)

    extra = {"run_id": run_id or "no-run-id"}
    logger.debug(
        "codex ▶ %.120s  (cwd=%s, hash=%s)",
        prompt, cwd, prompt_hash,
        extra=extra,
    )

    attempts = 1 + max(retries, 0)
    last_result: Optional[CodexResult] = None

    for attempt in range(1, attempts + 1):
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                cwd=cwd,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
                # shell=False — safe; npx resolved via shutil.which (ASVS V5.3.8)
            )
        except subprocess.TimeoutExpired:
            elapsed = round(time.perf_counter() - t0, 2)
            logger.warning(
                "codex timed out (%ds, attempt %d/%d)",
                timeout, attempt, attempts,
                extra=extra,
            )
            last_result = CodexResult(
                stdout="",
                stderr=f"⏱  Codex timed out after {timeout}s.",
                returncode=-1,
                success=False,
                elapsed_seconds=elapsed,
                prompt_hash=prompt_hash,
            )
            if attempt < attempts:
                delay = _backoff_delay(attempt, backoff_base, backoff_max)
                logger.info("Backing off %.1fs before retry…", delay, extra=extra)
                time.sleep(delay)
            continue

        elapsed = round(time.perf_counter() - t0, 2)
        last_result = CodexResult(
            stdout=(proc.stdout or "").strip(),
            stderr=(proc.stderr or "").strip(),
            returncode=proc.returncode,
            success=proc.returncode == 0,
            elapsed_seconds=elapsed,
            prompt_hash=prompt_hash,
        )

        if last_result.success:
            logger.info(
                "codex ✅ %d chars in %.1fs (attempt %d)",
                len(last_result.stdout), elapsed, attempt,
                extra=extra,
            )
            return last_result

        logger.warning(
            "codex returned %d (attempt %d/%d): %s",
            proc.returncode, attempt, attempts, last_result.stderr[:200],
            extra=extra,
        )

        if attempt < attempts:
            delay = _backoff_delay(attempt, backoff_base, backoff_max)
            logger.info("Backing off %.1fs before retry…", delay, extra=extra)
            time.sleep(delay)

    # All attempts exhausted — return the last result.
    assert last_result is not None  # noqa: S101
    return last_result
