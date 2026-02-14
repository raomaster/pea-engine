# 🚀 PEA Engine v0.2

> **P**lanner → **E**xecutor → **A**uditor — a modular multi-agent CLI powered by Codex CLI subprocess.

All LLM reasoning runs through `npx codex exec` — **no OpenAI API key in Python**.

---

## Architecture

```mermaid
flowchart LR
    U([User]) -->|"--goal --mode"| CLI
    CLI --> R[Runner]
    R --> CTX[RunContext]

    subgraph Pipeline
        P["🧠 Planner"] -->|context| E["⚡ Executor"]
        E -->|context| A["🔍 Auditor"]
    end

    CTX --> Pipeline
    Pipeline -.->|subprocess| CX["npx codex exec"]
    Pipeline --> Cache[(PromptCache)]
```

### Run Modes

| Mode | Stages | Use Case |
|------|--------|----------|
| `fast` | Executor only | Quick changes, single-file edits |
| `smart` | Planner → Executor | Feature development with a plan |
| `full` | Planner → Executor → Auditor | Production changes with audit |

### Core Types

| Type | Module | Description |
|------|--------|-------------|
| `RunContext` | `core/context.py` | Typed state carrier: goal, path, mode, timings, stage outputs |
| `RunMode` | `core/context.py` | Enum: `fast`, `smart`, `full` |
| `StageOutput` | `core/context.py` | Result from a single pipeline stage |
| `CodexResult` | `core/codex_tool.py` | Structured subprocess result with timing + hash |
| `PeaAgent` | `core/agents.py` | Frozen dataclass: renders prompt → checks cache → calls Codex |
| `PromptCache` | `core/cache.py` | File-based SHA-256 prompt cache |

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
pip install -r requirements.txt
```

### Usage

```bash
# Full pipeline (default)
python cli.py run -g "build secure auth module" -p ./my-api

# Fast mode — executor only
python cli.py run -g "add a health check endpoint" -p . --mode fast

# Smart mode — plan + execute
python cli.py run -g "refactor payment service" -p ./svc --mode smart

# With caching
python cli.py run -g "add logging" -p . --cache-dir .pea-cache

# Custom timeout
python cli.py run -g "migrate database" -p . --timeout 600

# Version
python cli.py version
```

---

## CLI Reference

### `run`

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--goal` | `-g` | _(required)_ | Natural-language goal |
| `--path` | `-p` | `.` | Target project path |
| `--mode` | `-m` | `full` | `fast` / `smart` / `full` |
| `--timeout` | `-t` | `300` | Seconds per Codex call |
| `--cache-dir` | | _(none)_ | Directory for prompt caching |

### `version`

Print version string.

---

## Project Structure

```
pea-engine/
├── cli.py                  # Typer CLI (run, version)
├── core/
│   ├── __init__.py         # Public API exports
│   ├── agents.py           # PeaAgent + build_agents()
│   ├── cache.py            # PromptCache (file-based)
│   ├── codex_tool.py       # run_codex() — safe subprocess
│   ├── context.py          # RunContext, RunMode, StageOutput
│   ├── prompts.py          # Template registry + render()
│   └── runner.py           # Pipeline orchestration
├── pyproject.toml          # Project metadata + entry point
├── requirements.txt        # rich, typer
└── README.md
```

---

## Key Design Decisions

- **`shell=False`** — `npx` resolved via `shutil.which()` once at import time.
- **Typed context** — `RunContext` carries goal, mode, timings, and stage outputs.
- **Append-only prompts** — each stage appends the previous stage's stdout as `{context}`, avoiding full-prompt rewrites.
- **Prompt cache** — SHA-256 hash of the full prompt used as cache key; stored as plain text files.
- **Frozen agents** — `PeaAgent` is a frozen dataclass; all mutable state lives in `RunContext`.

---

## Dependencies

| Package | Min Version | Purpose |
|---------|-------------|---------|
| `rich` | 13.0 | Panels, Markdown, tables |
| `typer` | 0.9 | CLI framework |

Runtime: `npx codex` (not a pip package).

---

## License

MIT
