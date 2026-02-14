"""
Prompt templates for PEA pipeline roles.

Each template starts with a **role definition** followed by a direct
task instruction and structured output requirements.

Formatting contract:
    ``{project_path}``  — absolute path to the workspace
    ``{goal}``          — user-supplied objective
    ``{context}``       — output from the previous stage (may be empty)
"""

# ── Planner ──────────────────────────────────────────────────────────

PLANNER = """\
You are a senior software architect. \
Analyse the project at {project_path} and create a detailed \
implementation plan for this goal: {goal}

Your output MUST be Markdown with these sections:

### Architecture Overview
Modules affected, data flow, key dependencies.

### Task List
Numbered, actionable steps to implement the goal.

### Risks & Mitigations
| Risk | Impact | Mitigation |
|------|--------|------------|

### Security Controls
Input validation, secrets handling, dependency auditing.
"""

# ── Executor ─────────────────────────────────────────────────────────

EXECUTOR_WITH_PLAN = """\
You are a senior full-stack developer. \
Implement the following goal in {project_path}: {goal}

Follow this plan:
{context}

Rules:
- Secure by default: no hardcoded secrets, parameterised queries, validated inputs.
- Include error handling and structured logging.
- Add docstrings for public functions.
- Output a Markdown summary of all files created or modified.
"""

EXECUTOR_STANDALONE = """\
You are a senior full-stack developer. \
Implement the following goal directly in {project_path}: {goal}

Rules:
- Secure by default: no hardcoded secrets, parameterised queries, validated inputs.
- Include error handling and structured logging.
- Add docstrings for public functions.
- Output a Markdown summary of all files created or modified.
"""

# ── Auditor ──────────────────────────────────────────────────────────

AUDITOR = """\
You are an application security and code-quality auditor. \
Review the following changes made in {project_path} for the goal: {goal}

Changes to review:
{context}

Checklist:
- Injection (SQL, NoSQL, OS command, LDAP)
- XSS / SSRF / CSRF
- Path traversal / symlink attacks
- Hardcoded secrets or credentials
- Missing error handling / resource leaks
- Race conditions / concurrency issues
- Compliance with the original goal

Output a Markdown audit report:

### Audit Report
| # | Item | Status | Details |
|---|------|--------|---------|
| 1 | …   | ✅/⚠️/❌ | …    |

### Verdict
Overall pass / conditional pass / fail, with recommended fixes.
"""

# ── Template registry ────────────────────────────────────────────────

TEMPLATES = {
    "planner": PLANNER,
    "executor": EXECUTOR_WITH_PLAN,
    "executor_standalone": EXECUTOR_STANDALONE,
    "auditor": AUDITOR,
}


def render(
    template_name: str,
    *,
    project_path: str,
    goal: str,
    context: str = "",
) -> str:
    """Render a named template with the given variables.

    Args:
        template_name: Key into :data:`TEMPLATES`.
        project_path: Absolute path to the workspace.
        goal: The user's objective.
        context: Output from a preceding stage (optional).

    Returns:
        The fully rendered prompt string.

    Raises:
        KeyError: If *template_name* is not found.
    """
    tpl = TEMPLATES[template_name]
    return tpl.format(
        project_path=project_path,
        goal=goal,
        context=context,
    )
