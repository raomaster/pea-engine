"""
Codex CLI subprocess adapter — safe invocation (no ``shell=True``).

Resolves the ``npx`` binary path once at import time via
``shutil.which`` and reuses it for every call, avoiding shell
injection and reducing per-call overhead.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ── Resolve npx binary once at import time ──────────────────────────
_NPX_PATH: Optional[str] = shutil.which("npx")


@dataclass(frozen=True, slots=True)
class CodexResult:
    """Structured result from a Codex CLI invocation."""

    stdout: str
    stderr: str
    returncode: int
    success: bool
    elapsed_seconds: float
    prompt_hash: str = ""


class CodexToolError(Exception):
    """Raised when the Codex CLI binary cannot be found."""


def _resolve_npx() -> str:
    """Return the absolute path to ``npx``, or raise."""
    global _NPX_PATH
    if _NPX_PATH is None:
        # Retry once — the binary may have been installed after import.
        _NPX_PATH = shutil.which("npx")
    if _NPX_PATH is None:
        raise CodexToolError(
            "❌ `npx` not found on PATH. "
            "Install Node.js and run: npm i -g @openai/codex"
        )
    return _NPX_PATH


def _hash_prompt(prompt: str) -> str:
    """Return a short SHA-256 hex digest for cache keying."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def run_codex(
    prompt: str,
    *,
    cwd: str = ".",
    timeout: int = 300,
    retries: int = 0,
) -> CodexResult:
    """Call ``npx codex exec <prompt>`` safely (no shell) and return a
    structured :class:`CodexResult`.

    Args:
        prompt: Natural-language instruction for Codex.
        cwd: Working directory for the subprocess.
        timeout: Max seconds before the process is killed.
        retries: Number of automatic retries on non-zero exit.

    Returns:
        A :class:`CodexResult` with stdout, stderr, exit code, timing,
        and a short hash of the prompt (useful for caching).

    Raises:
        CodexToolError: If ``npx`` is not found on ``PATH``.
    """
    npx = _resolve_npx()
    cmd = [npx, "codex", "exec", prompt]
    prompt_hash = _hash_prompt(prompt)

    logger.debug("codex ▶ %.120s  (cwd=%s, hash=%s)", prompt, cwd, prompt_hash)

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
                # shell=False — safe; npx resolved via shutil.which
            )
        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - t0
            logger.warning("codex timed out (%ds, attempt %d/%d)", timeout, attempt, attempts)
            last_result = CodexResult(
                stdout="",
                stderr=f"⏱  Codex timed out after {timeout}s.",
                returncode=-1,
                success=False,
                elapsed_seconds=round(elapsed, 2),
                prompt_hash=prompt_hash,
            )
            continue

        elapsed = time.perf_counter() - t0
        last_result = CodexResult(
            stdout=(proc.stdout or "").strip(),
            stderr=(proc.stderr or "").strip(),
            returncode=proc.returncode,
            success=proc.returncode == 0,
            elapsed_seconds=round(elapsed, 2),
            prompt_hash=prompt_hash,
        )

        if last_result.success:
            logger.info(
                "codex ✅ %d chars in %.1fs (attempt %d)",
                len(last_result.stdout), elapsed, attempt,
            )
            return last_result

        logger.warning(
            "codex returned %d (attempt %d/%d): %s",
            proc.returncode, attempt, attempts, last_result.stderr[:200],
        )

    # All attempts exhausted — return the last result.
    assert last_result is not None
    return last_result