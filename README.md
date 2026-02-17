# 🫛 PEA Engine v0.2.0

> **P**lanner → **E**xecutor → **A**uditor — a secure multi-agent CLI pipeline for AI-assisted code generation.

PEA generates code that meets industry security standards by injecting OWASP, NIST, and CWE policies directly into the AI prompts, then auditing the output against structured checklists.

---

## Security Standards Compliance

| Standard | Version | How It's Applied |
|----------|---------|-----------------|
| **OWASP ASVS** | 5.0 | 14-chapter checklist injected into Auditor prompts |
| **OWASP Top 10 LLM** | 2025 | Prompt injection defense, output handling, agency controls |
| **NIST SP 800-218 (SSDF)** | 1.1 | Secure development lifecycle practices |
| **NIST SP 800-53** | Rev 5 | Logging (AU-3), error handling (SI-11), config (SC-12) |
| **NIST AI RMF / AI 600-1** | 1.0 | GenAI risk management controls |
| **CWE/SANS Top 25** | 2025 | All 25 prevention rules in Executor/Auditor prompts |
| **SLSA** | 1.0 | Dependency pinning, provenance tracking |
| **DORA Metrics** | — | CI/CD-ready architecture for DF, LT, CFR, MTTR |

---

## Architecture

```mermaid
flowchart TD
    CLI["cli.py<br/>--goal, --policy, --strict, --verbose"] --> CFG["config.py<br/>pydantic-settings + .env"]
    CLI --> POL["policies/loader.py"]
    POL --> YAML["YAML Rulesets<br/>base • asvs • cwe • llm"]
    CLI --> CTX["context.py<br/>run_id • security_policy"]

    CTX --> RUN["runner.py<br/>orchestration"]
    RUN --> AGT["agents.py<br/>ExecutorFn Protocol"]
    AGT --> PRM["prompts.py<br/>policy injection<br/>injection defense"]
    AGT --> CDX["codex_tool.py<br/>@lru_cache • backoff"]
    RUN --> RND["renderer.py<br/>PipelineRenderer Protocol"]

    EXC["exceptions.py"] -.-> CTX & CDX & CLI & AGT
```

### How Security Policies Flow Into Generated Code

```mermaid
flowchart LR
    Y[("YAML Policies")] --> L["PolicyLoader"]
    L --> |"11K chars"| P["🧠 Planner<br/>+STRIDE threat model<br/>+security architecture"]
    L --> |"11K chars"| E["⚡ Executor<br/>+mandatory rules<br/>+quality gates"]
    L --> |"6K chars"| A["🔍 Auditor<br/>+ASVS checklist<br/>+CWE Top 25<br/>+severity scoring"]
```

1. **Planner** receives the security policy and MUST produce a STRIDE threat model + security architecture per module.
2. **Executor** receives mandatory rules (no hardcoded secrets, type hints, docstrings, exception handling) and the full CWE Top 25 prevention list.
3. **Auditor** receives an OWASP ASVS 5.0 checklist, CWE/SANS Top 25, and structured verdict criteria (FAIL/CONDITIONAL/PASS).

### Run Modes

| Mode | Stages | Use Case |
|------|--------|----------|
| `fast` | Executor only | Quick changes, single-file edits |
| `smart` | Planner → Executor | Feature development with a plan |
| `full` | Planner → Executor → Auditor | Production changes with security audit |

---

## Quickstart

### Prerequisites

- Python 3.12+
- Node.js 18+ with npm
- Codex CLI: `npm i -g @openai/codex`

### Setup

```bash
git clone <repo-url> pea-engine && cd pea-engine
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -e ".[dev]"
cp .env.example .env            # Set your OPENAI_API_KEY
```

### Usage

```bash
# Full pipeline with security policies (default)
python cli.py run -g "build secure auth module" -p ./my-api

# Fast mode — executor only
python cli.py run -g "add a health check endpoint" -p . --mode fast

# Without security policies
python cli.py run -g "quick fix" -p . --no-policy

# Strict audit mode (stricter pass/fail thresholds)
python cli.py run -g "payment service" -p ./svc --strict

# Verbose logging (debug level)
python cli.py run -g "add logging" -p . -v

# With caching + custom timeout
python cli.py run -g "migrate database" -p . --cache-dir .pea-cache -t 600

# Version
python cli.py version
```

---

## CLI Reference

### `run`

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--goal` | `-g` | _(required)_ | Natural-language goal (3–5000 chars) |
| `--path` | `-p` | `.` | Target project path (must exist) |
| `--mode` | `-m` | `full` | `fast` / `smart` / `full` |
| `--timeout` | `-t` | `300` | Seconds per Codex CLI call |
| `--cache-dir` | | _(none)_ | Directory for prompt caching |
| `--no-policy` | | `false` | Disable security policy injection |
| `--strict` | | `false` | Stricter audit verdict thresholds |
| `--verbose` | `-v` | `false` | DEBUG-level logging |
| `--quiet` | `-q` | `false` | Only ERROR-level logging |

### `version`

Print version string.

---

## Project Structure

```
pea-engine/
├── cli.py                      # Typer CLI entry point
├── core/
│   ├── __init__.py             # Public API exports
│   ├── agents.py               # PeaAgent + ExecutorFn Protocol (DIP)
│   ├── cache.py                # PromptCache (file-based SHA-256)
│   ├── codex_tool.py           # Safe subprocess adapter (@lru_cache, backoff)
│   ├── config.py               # Centralized config (pydantic-settings)
│   ├── context.py              # RunContext, RunMode, StageOutput
│   ├── exceptions.py           # Typed exception hierarchy (10 classes)
│   ├── prompts.py              # Template registry + policy injection
│   ├── renderer.py             # PipelineRenderer Protocol + RichRenderer
│   └── runner.py               # Pipeline orchestration (SRP)
├── policies/
│   ├── __init__.py
│   ├── loader.py               # YAML → Markdown policy renderer
│   ├── base_policy.yaml        # 11 security domains (always active)
│   ├── owasp_asvs.yaml         # ASVS 5.0 audit checklist (V1-V14)
│   ├── cwe_top25.yaml          # All 25 CWE/SANS 2025 with prevention rules
│   └── llm_security.yaml       # OWASP LLM Top 10 2025
├── pyproject.toml              # Deps, ruff, pytest, bandit, pyright config
├── .env.example                # Environment variable template
├── SECURITY.md                 # Security policy & vulnerability reporting
└── README.md
```

---

## Core Types

| Type | Module | Description |
|------|--------|-------------|
| `PeaSettings` | `core/config.py` | Validated config via pydantic-settings |
| `RunContext` | `core/context.py` | Typed state: goal, path, mode, run_id, security_policy |
| `RunMode` | `core/context.py` | Enum: `fast`, `smart`, `full` |
| `StageOutput` | `core/context.py` | Result from a single pipeline stage |
| `CodexResult` | `core/codex_tool.py` | Structured subprocess result with timing |
| `PeaAgent` | `core/agents.py` | Frozen dataclass with injected executor |
| `ExecutorFn` | `core/agents.py` | Protocol for executor dependency injection |
| `PipelineRenderer` | `core/renderer.py` | Protocol for swappable output rendering |
| `PromptCache` | `core/cache.py` | File-based SHA-256 prompt cache |

---

## Security Controls

### Prompt Injection Defense (OWASP LLM01:2025)

- User-supplied `goal` wrapped in `<<<USER_DATA_START>>>` / `<<<USER_DATA_END>>>` delimiters
- Injection pattern detection (regex) flags attempts without blocking
- System instructions marked as non-revealable
- Security policies declared as "non-negotiable" in system prompt

### Input Validation (ASVS V5.1, CWE-20)

- Goal: 3–5000 characters, non-empty
- Path: must exist and be a directory
- Timeout: must be > 0
- API keys: validated against placeholder patterns (CWE-798)

### Subprocess Safety (ASVS V5.3, CWE-78)

- `shell=False` always — no OS command injection
- `npx` resolved via `shutil.which()` with `@lru_cache`
- Explicit timeouts on every subprocess call
- Exponential backoff with full jitter on retries (NIST SI-17)

### Correlation & Audit Trail (NIST AU-3)

- Every run gets a unique `run_id` (UUID hex)
- All log entries include `run_id` via custom `RunIdFilter`
- `created_at` timestamp in UTC for audit compliance

---

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| `pydantic-settings` for config | Typed validation, .env loading, environment variable override |
| YAML policies (not hardcoded) | Extensible, versionable, language-agnostic rulesets |
| `ExecutorFn` Protocol | Dependency injection enables testing with mocks (SOLID DIP) |
| `PipelineRenderer` Protocol | Swappable output (Rich CLI, JSON, silent) without touching logic (SOLID SRP/OCP) |
| `@lru_cache` for npx resolution | Thread-safe, no mutable global state |
| Prompt delimiters for LLM safety | Industry-standard prompt/data separation (OWASP LLM01) |
| Typed exception hierarchy | Enables specific catch handlers, actionable error messages (ASVS V7.1) |

---

## Dependencies

| Package | Version Range | Purpose |
|---------|---------------|---------|
| `rich` | >=13.0, <14.0 | Terminal panels, tables, Markdown |
| `typer` | >=0.9, <1.0 | CLI framework |
| `pydantic-settings` | >=2.0, <3.0 | Typed configuration + .env loading |
| `python-dotenv` | >=1.0, <2.0 | .env file parsing |
| `pyyaml` | >=6.0, <7.0 | Security policy YAML loading |

### Dev Dependencies

| Package | Purpose |
|---------|---------|
| `pytest` + `pytest-cov` | Testing + coverage (target: 80%+) |
| `ruff` | Linting + formatting (includes bandit rules) |
| `bandit` | SAST security scanning |
| `pip-audit` | Dependency vulnerability scanning (SCA) |

Runtime: `npx codex` (Node.js, not a pip package).

---

## License

MIT
