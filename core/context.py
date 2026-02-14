"""
Typed run context — carries state across all PEA pipeline stages.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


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
        stage_outputs: Ordered list of stage results.
        timings: Mapping of stage names to elapsed seconds.
        metadata: Arbitrary extra data.
    """

    goal: str
    project_path: str
    mode: RunMode = RunMode.FULL
    timeout: int = 300
    cache_dir: Optional[str] = None

    # Populated during execution
    stage_outputs: list[StageOutput] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    _start_time: float = field(default_factory=time.perf_counter, repr=False)

    def __post_init__(self) -> None:
        self.project_path = os.path.abspath(self.project_path)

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
