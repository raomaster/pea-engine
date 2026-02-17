"""
Security policy loader — reads YAML rulesets and renders them into
prompt-injectable Markdown.

Standards:
    OWASP LLM01:2025  — Prompt/data separation
    OWASP LLM07:2025  — System prompt leakage prevention
    NIST AI RMF       — Govern + Measure
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

import yaml

from core.exceptions import PolicyError

logger = logging.getLogger(__name__)

_DEFAULT_POLICIES = [
    "base_policy",
    "owasp_asvs",
    "cwe_top25",
    "llm_security",
]


def _load_yaml(path: Path) -> dict[str, Any]:
    """Load and parse a YAML file, raising :class:`PolicyError` on failure."""
    if not path.is_file():
        raise PolicyError(
            f"Policy file not found: {path}",
            details=f"Expected at {path.resolve()}",
        )
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise PolicyError(
            f"Invalid YAML in {path.name}: {exc}",
            details=str(exc),
        ) from exc
    if not isinstance(data, dict):
        raise PolicyError(
            f"Policy {path.name} must be a YAML mapping, got {type(data).__name__}",
        )
    return data


def _render_rules(data: dict[str, Any]) -> str:
    """Render a base_policy-style YAML into a Markdown rules block."""
    lines: list[str] = []
    name = data.get("name", "Unnamed Policy")
    lines.append(f"### {name}\n")

    rules = data.get("rules", {})
    if isinstance(rules, dict):
        for section, body in rules.items():
            if isinstance(body, dict):
                desc = body.get("description", section)
                lines.append(f"**{desc}**\n")
                for item in body.get("items", []):
                    lines.append(f"- {item}")
                lines.append("")
            elif isinstance(body, list):
                lines.append(f"**{section}**\n")
                for item in body:
                    lines.append(f"- {item}")
                lines.append("")
    return "\n".join(lines)


def _render_checklist(data: dict[str, Any]) -> str:
    """Render an ASVS-style categories YAML into a Markdown checklist."""
    lines: list[str] = []
    name = data.get("name", "Unnamed Checklist")
    lines.append(f"### {name}\n")

    for cat in data.get("categories", []):
        cat_id = cat.get("id", "?")
        cat_name = cat.get("name", "")
        lines.append(f"**{cat_id} — {cat_name}**\n")
        for check in cat.get("checks", []):
            lines.append(f"- [ ] {check}")
        lines.append("")
    return "\n".join(lines)


def _render_cwe(data: dict[str, Any]) -> str:
    """Render CWE Top 25-style YAML into a Markdown table."""
    lines: list[str] = []
    name = data.get("name", "CWE Rules")
    lines.append(f"### {name}\n")
    lines.append("| # | CWE | Name | Prevention |")
    lines.append("|---|-----|------|------------|")

    for rule in data.get("rules", []):
        rank = rule.get("rank", "?")
        cwe = rule.get("cwe", "?")
        rname = rule.get("name", "")
        prev = rule.get("prevention", "")
        lines.append(f"| {rank} | {cwe} | {rname} | {prev} |")

    lines.append("")
    return "\n".join(lines)


def _render_llm(data: dict[str, Any]) -> str:
    """Render LLM security policy into Markdown."""
    lines: list[str] = []
    name = data.get("name", "LLM Security")
    lines.append(f"### {name}\n")

    for risk in data.get("risks", []):
        rid = risk.get("id", "?")
        rname = risk.get("name", "")
        lines.append(f"**{rid} — {rname}**\n")
        for ctrl in risk.get("controls", []):
            lines.append(f"- {ctrl}")
        lines.append("")
    return "\n".join(lines)


def _auto_render(filename: str, data: dict[str, Any]) -> str:
    """Pick the right renderer based on filename or content."""
    if "categories" in data:
        return _render_checklist(data)
    if filename.startswith("cwe"):
        return _render_cwe(data)
    if "risks" in data:
        return _render_llm(data)
    return _render_rules(data)


def load_policies(
    policies_dir: str | Path,
    policy_names: list[str] | None = None,
) -> str:
    """Load security policies and return rendered Markdown.

    Args:
        policies_dir: Path to the policies/ directory.
        policy_names: Names of policies to load (without .yaml extension).
                      Defaults to all standard policies.

    Returns:
        A single Markdown string with all policies rendered, ready to
        inject into prompts.
    """
    policies_path = Path(policies_dir)
    names = policy_names or _DEFAULT_POLICIES

    sections: list[str] = []
    loaded: list[str] = []

    sections.append("## 🔒 PEA Security Policy\n")
    sections.append(
        "> The following rules are MANDATORY. Code that violates these "
        "rules will be REJECTED by the auditor.\n"
    )

    for name in names:
        yaml_path = policies_path / f"{name}.yaml"
        if not yaml_path.is_file():
            logger.warning("Policy %s not found at %s, skipping.", name, yaml_path)
            continue
        data = _load_yaml(yaml_path)
        rendered = _auto_render(name, data)
        sections.append(rendered)
        loaded.append(name)

    if not loaded:
        logger.warning("No policies loaded from %s", policies_path)
        return ""

    result = "\n".join(sections)
    digest = hashlib.sha256(result.encode()).hexdigest()[:8]
    logger.info(
        "Loaded %d policies (%s) — %d chars, hash=%s",
        len(loaded), ", ".join(loaded), len(result), digest,
    )
    return result


def load_auditor_checklist(
    policies_dir: str | Path,
) -> str:
    """Load OWASP ASVS + CWE checklists formatted for the Auditor.

    Returns a Markdown block with structured checklists and severity
    scoring criteria.
    """
    policies_path = Path(policies_dir)
    sections: list[str] = []

    sections.append("## 📋 Audit Checklist\n")
    sections.append(
        "> Rate each finding: **CRITICAL** / **HIGH** / **MEDIUM** / "
        "**LOW** / **INFO**\n"
        "> Map each finding to its CWE ID and ASVS control.\n"
    )

    # ASVS checklist
    asvs_path = policies_path / "owasp_asvs.yaml"
    if asvs_path.is_file():
        data = _load_yaml(asvs_path)
        sections.append(_render_checklist(data))

    # CWE Top 25
    cwe_path = policies_path / "cwe_top25.yaml"
    if cwe_path.is_file():
        data = _load_yaml(cwe_path)
        sections.append(_render_cwe(data))

    # Verdict criteria
    sections.append("## Verdict Criteria\n")
    sections.append("- ❌ **FAIL**: Any CRITICAL or ≥3 HIGH findings")
    sections.append("- ⚠️ **CONDITIONAL**: 1-2 HIGH or ≥3 MEDIUM findings")
    sections.append("- ✅ **PASS**: No HIGH+, ≤2 MEDIUM findings\n")

    return "\n".join(sections)
