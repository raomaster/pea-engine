"""
PEA agent roles — lightweight wrappers that render prompts, check
the cache, and call Codex CLI via subprocess.

Each :class:`PeaAgent` is stateless; all mutable state lives in the
:class:`~core.context.RunContext` that is passed to :meth:`run`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from .cache import PromptCache
from .codex_tool import run_codex, CodexResult, _hash_prompt
from .context import RunContext, StageOutput
from .prompts import render

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PeaAgent:
    """A single PEA pipeline role.

    Attributes:
        name: Human-readable role name (e.g. ``"Planner"``).
        template_name: Key into :data:`core.prompts.TEMPLATES`.
    """

    name: str
    template_name: str

    def run(self, ctx: RunContext, cache: Optional[PromptCache] = None) -> StageOutput:
        """Render the prompt, optionally check the cache, call Codex CLI,
        record the result in *ctx*, and return a :class:`StageOutput`.
        """
        # Choose context: last stage stdout or empty
        context = ctx.last_stdout()

        prompt = render(
            self.template_name,
            project_path=ctx.project_path,
            goal=ctx.goal,
            context=context,
        )

        prompt_hash = _hash_prompt(prompt)

        # ── Cache lookup ─────────────────────────────────────────────
        if cache is not None:
            cached = cache.get(prompt_hash)
            if cached is not None:
                logger.info("[%s] cache HIT — skipping Codex call", self.name)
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

        # ── Codex invocation ─────────────────────────────────────────
        logger.info("[%s] calling Codex CLI…", self.name)
        result: CodexResult = run_codex(
            prompt,
            cwd=ctx.project_path,
            timeout=ctx.timeout,
        )

        # Store in cache on success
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
        return output


# ── Factory ──────────────────────────────────────────────────────────

def build_agents(standalone_executor: bool = False) -> dict[str, PeaAgent]:
    """Return a dict of ``{role: PeaAgent}`` instances.

    Args:
        standalone_executor: If ``True``, the executor uses the
            standalone template (no plan context) for *fast* mode.
    """
    executor_tpl = "executor_standalone" if standalone_executor else "executor"
    return {
        "planner": PeaAgent(name="Planner", template_name="planner"),
        "executor": PeaAgent(name="Executor", template_name=executor_tpl),
        "auditor": PeaAgent(name="Auditor", template_name="auditor"),
    }
