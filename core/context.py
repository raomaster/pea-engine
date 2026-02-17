"""
Typed run context — carries state across all PEA pipeline stages.

Standards:
    NIST AU-3    — Correlation ID for audit trail
    ASVS V5.1   — Input validation at trust boundary
    12-Factor    — Config from environment, not hardcoded
"""

from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from .exceptions import GoalValidationError, PathValidationError


class RunMode(str, Enum):
    """Pipeline execution modes."""

    FAST = "fast"    # Executor only
    SMART = "smart"  # Planner → Executor
    FULL = "full"    # Planner → Executor → Auditor


@dataclass
class StageOutput:
    """Output captured from a single pipeline stage."""

    stage: str
    stdout: str
    stderr: str
    returncode: int
    elapsed_seconds: float
    success: bool
    prompt_hash: str = ""


@dataclass
class RunContext:
    """Mutable context object shared across all stages of a PEA run.

    Attributes:
        goal: The natural-language objective.
        project_path: Absolute path to the target project.
        mode: Pipeline mode (fast / smart / full).
        timeout: Max seconds per Codex call.
        cache_dir: Optional directory for prompt-level caching.
        run_id: Unique correlation ID for this run (NIST AU-3).
        created_at: UTC timestamp of run creation.
        security_policy: Rendered policy text injected into prompts.
        policy_names: Active policies for this run.
        stage_outputs: Ordered list of stage results.
        timings: Mapping of stage names to elapsed seconds.
        metadata: Arbitrary extra data.
    """

    goal: str
    project_path: str
    mode: RunMode = RunMode.FULL
    timeout: int = 300
    cache_dir: Optional[str] = None

    # ── Correlation & audit (NIST AU-3) ──────────────────────────────
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    # ── Security policy ──────────────────────────────────────────────
    security_policy: str = ""
    policy_names: List[str] = field(default_factory=list)

    # ── Populated during execution ───────────────────────────────────
    stage_outputs: list[StageOutput] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    _start_time: float = field(default_factory=time.perf_counter, repr=False)

    def __post_init__(self) -> None:
        """Validate inputs at the trust boundary (ASVS V5.1)."""
        self._validate_goal()
        self._validate_path()
        self._validate_timeout()

    # ── Validation (ASVS V5.1, CWE-20) ──────────────────────────────

    def _validate_goal(self) -> None:
        if not self.goal or not self.goal.strip():
            raise GoalValidationError(
                "Goal cannot be empty.",
                details="Provide a natural-language objective via --goal.",
            )
        if len(self.goal) > 5000:
            raise GoalValidationError(
                f"Goal too long ({len(self.goal)} chars, max 5000).",
                details="Shorten your goal description.",
            )

    def _validate_path(self) -> None:
        self.project_path = os.path.abspath(self.project_path)
        if not os.path.isdir(self.project_path):
            raise PathValidationError(
                f"Project path not found: {self.project_path}",
                details="Provide a valid directory via --path.",
            )

    def _validate_timeout(self) -> None:
        if self.timeout <= 0:
            raise GoalValidationError(
                f"Timeout must be > 0, got {self.timeout}.",
                details="Set a positive timeout via --timeout.",
            )

    # ── Helpers ──────────────────────────────────────────────────────

    def add_stage(self, output: StageOutput) -> None:
        """Record a stage result and its timing."""
        self.stage_outputs.append(output)
        self.timings[output.stage] = output.elapsed_seconds

    def last_stdout(self) -> str:
        """Return stdout from the most recent stage, or empty string."""
        if self.stage_outputs:
            return self.stage_outputs[-1].stdout
        return ""

    @property
    def total_elapsed(self) -> float:
        """Seconds since the context was created."""
        return round(time.perf_counter() - self._start_time, 2)

    @property
    def all_success(self) -> bool:
        """True if every stage completed successfully."""
        return all(s.success for s in self.stage_outputs)

    @property
    def stages_run(self) -> list[str]:
        """Names of stages that have been executed."""
        return [s.stage for s in self.stage_outputs]
