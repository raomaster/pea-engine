"""
PEA Engine CLI — Planner → Executor → Auditor pipeline.

All LLM reasoning runs through Codex CLI via subprocess.
No OpenAI API key is required in this Python process.

Usage::

    python cli.py run -g "build auth module" -p ./my-api
    python cli.py run -g "refactor service" --mode fast
    python cli.py version
"""

from __future__ import annotations

import os

import typer
from rich.console import Console

from core.context import RunContext, RunMode
from core.runner import run_pea_pipeline

console = Console()

__version__ = "0.2.0"

app = typer.Typer(
    name="pea",
    help=(
        "PEA Engine — Planner → Executor → Auditor multi-agent CLI.\n\n"
        "All reasoning runs through Codex CLI (subprocess). "
        "No API key needed in Python."
    ),
    add_completion=False,
    no_args_is_help=True,
)


@app.command()
def run(
    goal: str = typer.Option(
        ...,
        "--goal", "-g",
        help="Natural-language goal for the agents.",
    ),
    path: str = typer.Option(
        ".",
        "--path", "-p",
        help="Path to the target project workspace.",
    ),
    mode: RunMode = typer.Option(
        RunMode.FULL.value,
        "--mode", "-m",
        help="Pipeline mode: fast (executor only), smart (plan+exec), full (plan+exec+audit).",
    ),
    timeout: int = typer.Option(
        300,
        "--timeout", "-t",
        help="Max seconds per Codex CLI call.",
    ),
    cache_dir: str = typer.Option(
        "",
        "--cache-dir",
        help="Directory for prompt-level caching. Empty = no cache.",
    ),
) -> None:
    """Run the PEA multi-agent pipeline."""

    # ── Validate path ────────────────────────────────────────────────
    abs_path = os.path.abspath(path)
    if not os.path.isdir(abs_path):
        console.print(f"[bold red]✖  Path not found:[/bold red] {abs_path}")
        raise typer.Exit(code=1)

    # ── Build context ────────────────────────────────────────────────
    ctx = RunContext(
        goal=goal,
        project_path=abs_path,
        mode=mode,
        timeout=timeout,
        cache_dir=cache_dir or None,
    )

    # ── Run ──────────────────────────────────────────────────────────
    result = run_pea_pipeline(ctx)

    raise typer.Exit(code=0 if result.all_success else 1)


@app.command()
def version() -> None:
    """Print the PEA Engine version."""
    console.print(f"[bold cyan]pea-engine[/bold cyan] v{__version__}")


@app.command()
def hello() -> None:
    """Print a hello message."""
    console.print("hello")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
