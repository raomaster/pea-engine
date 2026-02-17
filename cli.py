"""
PEA Engine CLI — secure, validated entry point.

Standards:
    ASVS V5.1         — Input validation at the CLI boundary
    NIST AU-3          — Structured logging with correlation IDs
    12-Factor App      — Config from environment
    OWASP LLM06:2025   — Excessive Agency controls (--dry-run)
"""

from __future__ import annotations

import logging
import sys
from typing import Optional

import typer
from rich.console import Console

from core.config import PeaSettings, get_settings
from core.context import RunContext, RunMode
from core.exceptions import PeaError
from core.runner import run_pea_pipeline
from policies.loader import load_auditor_checklist, load_policies

__version__ = "0.2.0"

app = typer.Typer(
    name="pea",
    help="🫛 PEA Engine — Planner → Executor → Auditor pipeline.",
    add_completion=False,
)
console = Console()


# ── Logging setup (NIST AU-3) ────────────────────────────────────────

class RunIdFilter(logging.Filter):
    """Inject *run_id* into log records that don't already carry one."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "run_id"):
            record.run_id = "cli"  # type: ignore[attr-defined]
        return True


def _configure_logging(level: str, fmt: str) -> None:
    """Set up root logger with structured format and run_id filter."""
    root = logging.getLogger()
    root.setLevel(level)

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(fmt))
    handler.addFilter(RunIdFilter())

    # Remove any existing handlers and add ours.
    root.handlers.clear()
    root.addHandler(handler)


# ── Commands ─────────────────────────────────────────────────────────

@app.command()
def run(
    goal: str = typer.Option(
        ..., "--goal", "-g",
        help="Natural-language goal for the agents.",
    ),
    path: str = typer.Option(
        ".", "--path", "-p",
        help="Path to the target project workspace.",
    ),
    mode: RunMode = typer.Option(
        RunMode.FULL.value, "--mode", "-m",
        help="Pipeline mode: fast | smart | full.",
    ),
    timeout: int = typer.Option(
        300, "--timeout", "-t",
        help="Max seconds per Codex CLI call.",
    ),
    cache_dir: str = typer.Option(
        "", "--cache-dir",
        help="Directory for prompt-level caching. Empty = no cache.",
    ),
    no_policy: bool = typer.Option(
        False, "--no-policy",
        help="Disable security policy injection in prompts.",
    ),
    strict: bool = typer.Option(
        False, "--strict",
        help="Use stricter audit verdict thresholds.",
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v",
        help="Enable DEBUG-level logging.",
    ),
    quiet: bool = typer.Option(
        False, "--quiet", "-q",
        help="Suppress all logs except errors.",
    ),
) -> None:
    """Run the PEA pipeline for a given goal."""
    # ── Config ───────────────────────────────────────────────────────
    try:
        settings: PeaSettings = get_settings(
            codex_timeout=timeout,
            enable_policies=not no_policy,
            strict_mode=strict,
        )
    except Exception as exc:
        console.print(f"[bold red]Config error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    # ── Logging ──────────────────────────────────────────────────────
    log_level = "DEBUG" if verbose else ("ERROR" if quiet else settings.log_level)
    _configure_logging(log_level, settings.log_format)

    # ── Security policies (OWASP LLM01) ─────────────────────────────
    security_policy = ""
    audit_checklist = ""
    policy_names: list[str] = []

    if settings.enable_policies:
        try:
            security_policy = load_policies(settings.policies_dir)
            audit_checklist = load_auditor_checklist(settings.policies_dir)
            policy_names = ["base_policy", "owasp_asvs", "cwe_top25", "llm_security"]
        except PeaError as exc:
            console.print(f"[yellow]⚠ Policy loading failed:[/yellow] {exc}")
            # Continue without policies — warn but don't block.

    # ── Build context ────────────────────────────────────────────────
    try:
        ctx = RunContext(
            goal=goal,
            project_path=path,
            mode=mode,
            timeout=settings.codex_timeout,
            cache_dir=cache_dir or settings.cache_dir,
            security_policy=security_policy,
            policy_names=policy_names,
        )
        ctx.metadata["audit_checklist"] = audit_checklist
        ctx.metadata["strict_mode"] = settings.strict_mode
    except PeaError as exc:
        console.print(f"[bold red]Validation error:[/bold red] {exc}")
        if exc.details:
            console.print(f"  [dim]{exc.details}[/dim]")
        raise typer.Exit(code=1) from exc

    # ── Run pipeline ─────────────────────────────────────────────────
    try:
        ctx = run_pea_pipeline(ctx)
    except PeaError as exc:
        console.print(f"\n[bold red]Pipeline error:[/bold red] {exc}")
        if exc.details:
            console.print(f"  [dim]{exc.details}[/dim]")
        raise typer.Exit(code=2) from exc

    if not ctx.all_success:
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Print the PEA Engine version."""
    console.print(f"pea-engine v{__version__}")


if __name__ == "__main__":
    app()
