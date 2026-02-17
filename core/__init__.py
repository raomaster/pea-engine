"""
PEA Engine — Planner → Executor → Auditor pipeline.

Public API re-exports for external consumers.
"""

from .agents import PeaAgent, build_agents
from .cache import PromptCache
from .codex_tool import CodexResult, run_codex
from .config import PeaSettings, get_settings, validate_secret
from .context import RunContext, RunMode, StageOutput
from .exceptions import (
    CacheError,
    CodexError,
    CodexExecutionError,
    CodexNotFoundError,
    CodexTimeoutError,
    ConfigError,
    GoalValidationError,
    PathValidationError,
    PeaError,
    PipelineAbortedError,
    PipelineError,
    PolicyError,
    SecretValidationError,
    ValidationError,
)
from .renderer import PipelineRenderer, RichRenderer
from .runner import run_pea_pipeline

__all__ = [
    # Pipeline
    "run_pea_pipeline",
    "RunContext",
    "RunMode",
    "StageOutput",
    # Agents
    "PeaAgent",
    "build_agents",
    # Codex
    "CodexResult",
    "run_codex",
    # Config
    "PeaSettings",
    "get_settings",
    "validate_secret",
    # Cache
    "PromptCache",
    # Renderer
    "PipelineRenderer",
    "RichRenderer",
    # Exceptions
    "PeaError",
    "ConfigError",
    "SecretValidationError",
    "ValidationError",
    "GoalValidationError",
    "PathValidationError",
    "CodexError",
    "CodexNotFoundError",
    "CodexTimeoutError",
    "CodexExecutionError",
    "CacheError",
    "PipelineError",
    "PipelineAbortedError",
    "PolicyError",
]
