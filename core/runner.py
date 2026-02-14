"""
PEA pipeline runner — orchestrates stages based on run mode.

Modes:
    **fast**   — Executor only (standalone prompt, no plan).
    **smart**  — Planner → Executor.
    **full**   — Planner → Executor → Auditor.

Each stage is rendered in a Rich panel with duration and summary.
"""

from __future__ import annotations

import logging
from typing import Optional

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from .agents import build_agents
from .cache import PromptCache
from .context import RunContext, RunMode, StageOutput

logger = logging.getLogger(__name__)
console = Console()

__all__ = ["run_pea_pipeline"]


# ── Stage rendering ─────────────────────────────────────────────────

_STAGE_STYLES = {
    "Planner": ("🧠", "cyan"),
    "Executor": ("⚡", "yellow"),
    "Auditor": ("🔍", "green"),
}


def _print_stage_start(name: str, index: int, total: int) -> None:
    icon, _ = _STAGE_STYLES.get(name, ("▶", "white"))
    console.print(
        f"\n[bold yellow]▶ Stage {index}/{total}:[/bold yellow] "
        f"{icon} {name}…\n"
    )


def _print_stage_result(output: StageOutput) -> None:
    icon, style = _STAGE_STYLES.get(output.stage, ("▶", "white"))
    status = "✅" if output.success else "❌"
    title = f"{status} {icon} {output.stage}  ({output.elapsed_seconds:.1f}s)"

    if output.stdout:
        console.print(Panel(
            Markdown(output.stdout),
            title=title,
            border_style=style,
        ))
    else:
        console.print(f"[bold red]{title} — no output[/bold red]")
        if output.stderr:
            console.print(f"[dim red]{output.stderr[:500]}[/dim red]")


# ── Summary table ────────────────────────────────────────────────────

def _print_summary(ctx: RunContext) -> None:
    table = Table(title="Pipeline Summary", border_style="bright_blue")
    table.add_column("Stage", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Duration", justify="right")
    table.add_column("Output", justify="right")

    for s in ctx.stage_outputs:
        status = "[green]✅ pass[/green]" if s.success else "[red]❌ fail[/red]"
        table.add_row(
            s.stage,
            status,
            f"{s.elapsed_seconds:.1f}s",
            f"{len(s.stdout):,} chars",
        )

    console.print()
    console.print(table)
    console.print(
        f"\n[bold]Total:[/bold] {ctx.total_elapsed:.1f}s  │  "
        f"[bold]Mode:[/bold] {ctx.mode.value}  │  "
        f"[bold]Stages:[/bold] {len(ctx.stage_outputs)}"
    )


# ── Pipeline ─────────────────────────────────────────────────────────

def run_pea_pipeline(ctx: RunContext) -> RunContext:
    """Execute the PEA pipeline according to ``ctx.mode``.

    Args:
        ctx: A fully-populated :class:`RunContext`.

    Returns:
        The same *ctx*, now containing :attr:`stage_outputs` and
        :attr:`timings` for every stage that ran.
    """
    # ── Banner ───────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        f"[bold cyan]Goal:[/bold cyan]  {ctx.goal}\n"
        f"[bold cyan]Path:[/bold cyan]  {ctx.project_path}\n"
        f"[bold cyan]Mode:[/bold cyan]  {ctx.mode.value}",
        title="🚀 PEA Engine",
        subtitle="Planner → Executor → Auditor",
        border_style="bright_blue",
    ))

    # ── Determine stages based on mode ───────────────────────────────
    is_fast = ctx.mode == RunMode.FAST
    agents = build_agents(standalone_executor=is_fast)

    stages: list[str] = []
    if ctx.mode in (RunMode.SMART, RunMode.FULL):
        stages.append("planner")
    stages.append("executor")
    if ctx.mode == RunMode.FULL:
        stages.append("auditor")

    total = len(stages)

    # ── Optional cache ───────────────────────────────────────────────
    cache: Optional[PromptCache] = None
    if ctx.cache_dir:
        cache = PromptCache(ctx.cache_dir)

    # ── Execute stages ───────────────────────────────────────────────
    for idx, key in enumerate(stages, start=1):
        agent = agents[key]
        _print_stage_start(agent.name, idx, total)

        output = agent.run(ctx, cache=cache)
        _print_stage_result(output)

        if not output.success:
            console.print(
                f"\n[bold red]✖ Pipeline aborted at {agent.name}.[/bold red]\n"
            )
            break

    # ── Summary ──────────────────────────────────────────────────────
    _print_summary(ctx)

    if ctx.all_success:
        console.print("\n[bold green]✅ PEA pipeline complete![/bold green]\n")
    else:
        console.print("\n[bold red]❌ PEA pipeline finished with errors.[/bold red]\n")

    return ctx
