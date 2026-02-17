"""
PEA Agent — orchestrates prompt rendering, cache, and execution.

Each agent wraps a single pipeline role (Planner, Executor, Auditor).
The executor function is injected as a dependency rather than imported
directly, enabling testing with mocks.

Standards:
    SOLID DIP     — Executor injected, not imported
    NIST AU-3     — Correlation ID on every log
    OWASP LLM01   — Security policy injected into prompts
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Callable, Optional, Protocol

from .cache import PromptCache
from .codex_tool import CodexResult, run_codex
from .context import RunContext, StageOutput
from .prompts import render

logger = logging.getLogger(__name__)


# ── Executor Protocol (DIP — SOLID) ─────────────────────────────────

class ExecutorFn(Protocol):
    """Protocol for the executor callable (enables DI and mocking)."""

    def __call__(
        self,
        prompt: str,
        *,
        cwd: str,
        timeout: int,
        retries: int,
        run_id: str,
    ) -> CodexResult: ...


def _hash_prompt(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


# ── PeaAgent ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PeaAgent:
    """A single pipeline role (Planner, Executor, or Auditor).

    Attributes:
        name: Human-readable stage name (e.g. "Planner").
        template_name: Key into :data:`prompts.TEMPLATES`.
        executor: Callable that runs the prompt (default: :func:`run_codex`).
    """

    name: str
    template_name: str
    executor: ExecutorFn = run_codex  # type: ignore[assignment]

    def run(
        self,
        ctx: RunContext,
        cache: Optional[PromptCache] = None,
    ) -> StageOutput:
        """Execute this agent's role.

        1. Render the prompt with security policy injection.
        2. Check cache for a previous result.
        3. Call the executor (or use cached result).
        4. Record the output in the context.
        """
        extra = {"run_id": ctx.run_id}

        # Render prompt with security policy (OWASP LLM01)
        context_text = ctx.last_stdout()
        prompt = render(
            self.template_name,
            project_path=ctx.project_path,
            goal=ctx.goal,
            context=context_text,
            security_policy=ctx.security_policy,
            audit_checklist=(
                ctx.metadata.get("audit_checklist", "")
                if self.template_name == "auditor"
                else ""
            ),
        )
        prompt_hash = _hash_prompt(prompt)

        logger.info(
            "[%s] prompt rendered (%d chars, hash=%s)",
            self.name, len(prompt), prompt_hash,
            extra=extra,
        )

        # ── Cache check ──────────────────────────────────────────────
        if cache is not None:
            cached = cache.get(prompt_hash)
            if cached is not None:
                logger.info("[%s] cache HIT", self.name, extra=extra)
                output = StageOutput(
                    stage=self.name,
                    stdout=cached,
                    stderr="",
                    returncode=0,
                    elapsed_seconds=0.0,
                    success=True,
                    prompt_hash=prompt_hash,
                )
                ctx.add_stage(output)
                return output

        # ── Execute ──────────────────────────────────────────────────
        result: CodexResult = self.executor(
            prompt,
            cwd=ctx.project_path,
            timeout=ctx.timeout,
            retries=0,
            run_id=ctx.run_id,
        )

        if result.success and cache is not None:
            cache.put(result.prompt_hash, result.stdout)

        output = StageOutput(
            stage=self.name,
            stdout=result.stdout,
            stderr=result.stderr,
            returncode=result.returncode,
            elapsed_seconds=result.elapsed_seconds,
            success=result.success,
            prompt_hash=result.prompt_hash,
        )
        ctx.add_stage(output)

        logger.info(
            "[%s] %s in %.1fs",
            self.name,
            "✅" if output.success else "❌",
            output.elapsed_seconds,
            extra=extra,
        )

        return output


# ── Agent Factory ────────────────────────────────────────────────────

def build_agents(
    *,
    standalone_executor: bool = False,
    executor_fn: ExecutorFn | None = None,
) -> dict[str, PeaAgent]:
    """Build the standard PEA agent map.

    Args:
        standalone_executor: If True, use the standalone executor template.
        executor_fn: Optional override for the executor callable (DI).

    Returns:
        A dict mapping stage keys to :class:`PeaAgent` instances.
    """
    ex_fn = executor_fn or run_codex
    ex_template = "executor_standalone" if standalone_executor else "executor"

    return {
        "planner": PeaAgent(name="Planner", template_name="planner", executor=ex_fn),
        "executor": PeaAgent(name="Executor", template_name=ex_template, executor=ex_fn),
        "auditor": PeaAgent(name="Auditor", template_name="auditor", executor=ex_fn),
    }
