"""
Pipeline orchestration — separated from rendering (SRP).

The runner determines which stages to execute, builds agents,
and iterates through them. Rendering is handled by a separate
module (renderer.py).

Standards:
    SOLID SRP    — Orchestration only, no rendering
    NIST AU-3    — Correlation ID on all logs
    DORA CFR     — Pipeline stops on first failure
"""

from __future__ import annotations

import logging
from typing import Optional

from .agents import PeaAgent, build_agents
from .cache import PromptCache
from .context import RunContext, RunMode
from .renderer import PipelineRenderer, RichRenderer

logger = logging.getLogger(__name__)


def run_pea_pipeline(
    ctx: RunContext,
    *,
    renderer: PipelineRenderer | None = None,
) -> RunContext:
    """Orchestrate the PEA pipeline stages.

    Args:
        ctx: Fully initialised :class:`RunContext`.
        renderer: Output renderer (default: :class:`RichRenderer`).

    Returns:
        The same *ctx* with stage outputs populated.
    """
    extra = {"run_id": ctx.run_id}
    render = renderer or RichRenderer()

    render.banner(ctx)

    # ── Determine stages ─────────────────────────────────────────────
    is_fast = ctx.mode == RunMode.FAST
    agents = build_agents(standalone_executor=is_fast)

    stages: list[str] = []
    if ctx.mode in (RunMode.SMART, RunMode.FULL):
        stages.append("planner")
    stages.append("executor")
    if ctx.mode == RunMode.FULL:
        stages.append("auditor")

    total = len(stages)
    logger.info(
        "Pipeline started: mode=%s, stages=%s",
        ctx.mode.value, stages,
        extra=extra,
    )

    # ── Cache setup ──────────────────────────────────────────────────
    cache: Optional[PromptCache] = None
    if ctx.cache_dir:
        cache = PromptCache(ctx.cache_dir)

    # ── Execute stages ───────────────────────────────────────────────
    for idx, key in enumerate(stages, start=1):
        agent: PeaAgent = agents[key]
        render.stage_start(agent.name, idx, total)

        output = agent.run(ctx, cache=cache)
        render.stage_result(output)

        if not output.success:
            logger.error(
                "Pipeline aborted at %s (rc=%d)",
                agent.name, output.returncode,
                extra=extra,
            )
            render.pipeline_aborted(agent.name)
            break

    # ── Summary ──────────────────────────────────────────────────────
    render.summary(ctx)

    if ctx.all_success:
        logger.info("Pipeline completed successfully in %.1fs", ctx.total_elapsed, extra=extra)
        render.pipeline_success(ctx)
    else:
        logger.warning("Pipeline finished with failures in %.1fs", ctx.total_elapsed, extra=extra)
        render.pipeline_failure(ctx)

    return ctx
