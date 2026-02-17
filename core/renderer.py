"""
Pipeline rendering — separated from orchestration (SRP).

Defines a :class:`PipelineRenderer` Protocol so the output format
can be swapped (Rich CLI, JSON, silent, etc.) without touching the
pipeline logic.

Standards:
    SOLID SRP   — Rendering only, no orchestration
    SOLID OCP   — New renderers via Protocol, not subclassing
"""

from __future__ import annotations

from typing import Protocol

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .context import RunContext, StageOutput

console = Console()


# ── Renderer Protocol ────────────────────────────────────────────────

class PipelineRenderer(Protocol):
    """Protocol for pipeline output rendering (DIP)."""

    def banner(self, ctx: RunContext) -> None: ...
    def stage_start(self, name: str, idx: int, total: int) -> None: ...
    def stage_result(self, output: StageOutput) -> None: ...
    def summary(self, ctx: RunContext) -> None: ...
    def pipeline_aborted(self, stage_name: str) -> None: ...
    def pipeline_success(self, ctx: RunContext) -> None: ...
    def pipeline_failure(self, ctx: RunContext) -> None: ...


# ── Rich CLI Renderer ────────────────────────────────────────────────

class RichRenderer:
    """Rich-based terminal renderer (default)."""

    def banner(self, ctx: RunContext) -> None:
        console.print(
            Panel(
                f"[bold cyan]PEA Engine[/bold cyan]\n"
                f"[dim]Run ID: {ctx.run_id}[/dim]\n"
                f"Mode: [bold]{ctx.mode.value}[/bold]  •  "
                f"Timeout: {ctx.timeout}s\n"
                f"Path: {ctx.project_path}\n"
                f"Policies: {'✅ ' + ', '.join(ctx.policy_names) if ctx.policy_names else '⚠️  none'}",
                title="🫛 PEA",
                border_style="green",
            )
        )
        console.print()

    def stage_start(self, name: str, idx: int, total: int) -> None:
        console.print(
            f"\n[bold blue]▶ Stage {idx}/{total}: {name}[/bold blue]"
        )

    def stage_result(self, output: StageOutput) -> None:
        status = "[green]✅ Success[/green]" if output.success else "[red]❌ Failed[/red]"
        console.print(f"  {status}  ({output.elapsed_seconds:.1f}s)")

        if output.stdout:
            console.print(
                Panel(
                    output.stdout[:3000] + ("…" if len(output.stdout) > 3000 else ""),
                    title=f"{output.stage} Output",
                    border_style="dim",
                )
            )
        if output.stderr and not output.success:
            console.print(f"  [red dim]stderr: {output.stderr[:500]}[/red dim]")

    def summary(self, ctx: RunContext) -> None:
        table = Table(title="Pipeline Summary", border_style="dim")
        table.add_column("Stage", style="bold")
        table.add_column("Status")
        table.add_column("Time (s)", justify="right")

        for out in ctx.stage_outputs:
            status = "✅" if out.success else "❌"
            table.add_row(out.stage, status, f"{out.elapsed_seconds:.1f}")

        table.add_row(
            "[bold]Total[/bold]", "", f"[bold]{ctx.total_elapsed:.1f}[/bold]"
        )
        console.print()
        console.print(table)

    def pipeline_aborted(self, stage_name: str) -> None:
        console.print(
            f"\n[bold red]✖ Pipeline aborted at {stage_name}.[/bold red]\n"
        )

    def pipeline_success(self, ctx: RunContext) -> None:
        console.print(
            f"\n[bold green]✔ All stages passed![/bold green]  "
            f"(run_id={ctx.run_id}, {ctx.total_elapsed:.1f}s)\n"
        )

    def pipeline_failure(self, ctx: RunContext) -> None:
        console.print(
            f"\n[bold red]✖ Pipeline failed.[/bold red]  "
            f"(run_id={ctx.run_id}, {ctx.total_elapsed:.1f}s)\n"
        )
