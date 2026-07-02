"""Generate a complete, opinionated ``.claude/`` scaffold for a project.

The scaffold covers every project-level component of the Claude Code
configuration layout:

  * ``CLAUDE.md``               -- always-loaded project instructions
  * ``CLAUDE.local.md``         -- personal overrides (gitignored)
  * ``.claude/settings.json``   -- permission allow/deny lists
  * ``.claude/rules/``          -- modular, optionally path-scoped rules
  * ``.claude/commands/``       -- custom slash commands
  * ``.claude/skills/``         -- auto-invocable skill packages
  * ``.claude/agents/``         -- restricted subagent personas

Every generated file is plain text, so the output doubles as a living
reference for what belongs where.
"""

from __future__ import annotations

from pathlib import Path

SETTINGS_SCHEMA = "https://json.schemastore.org/claude-code-settings.json"

CLAUDE_MD = """\
# {name}

## Project overview
{name} is a Python project. Source lives in `src/`, tests in `tests/`.

## Commands
- Run tests: `python -m pytest tests/ -q`
- Lint: `python -m ruff check src/ tests/`
- Type-check: `python -m mypy src/`

## Conventions
- Use type hints on all public functions.
- Prefer small pure functions; avoid module-level state.
- Errors go through the shared logger in `src/{module}/log.py`,
  never bare `print` calls.

## Gotchas
- Strict typing is on: unused variables and implicit `Any` are errors.
- Import order is enforced by the linter; do not hand-sort imports.
"""

CLAUDE_LOCAL_MD = """\
# Personal overrides (not committed)

- Prefer verbose test output: run pytest with `-vv` when I ask for tests.
- When showing diffs, use unified format with 3 lines of context.
"""

SETTINGS_JSON = """\
{
  "$schema": "%s",
  "permissions": {
    "allow": [
      "Read",
      "Edit",
      "Write",
      "Glob",
      "Grep",
      "Bash(python -m pytest *)",
      "Bash(python -m ruff *)",
      "Bash(python -m mypy *)",
      "Bash(git status)",
      "Bash(git diff *)",
      "Bash(git log *)"
    ],
    "deny": [
      "Bash(rm -rf *)",
      "Bash(curl *)",
      "Bash(wget *)",
      "Read(.env)",
      "Read(.env.*)",
      "Read(./secrets/**)"
    ]
  }
}
""" % SETTINGS_SCHEMA

SETTINGS_LOCAL_JSON = """\
{
  "$schema": "%s",
  "permissions": {
    "allow": [
      "Bash(python -m http.server *)"
    ]
  }
}
""" % SETTINGS_SCHEMA

RULE_API = """\
---
paths:
  - "src/api/**"
  - "src/handlers/**"
---

# API conventions

- Every endpoint validates its payload before touching the database.
- Return typed response models, never raw dicts.
- New endpoints need a matching contract test in `tests/api/`.
"""

RULE_TESTING = """\
# Testing standards

- Write the failing test before the fix.
- One behaviour per test; name tests `test_<behaviour>_<condition>`.
- Never assert on log output; assert on return values and state.
"""

COMMAND_REVIEW = """\
Review the current uncommitted changes.

## Diff
!`git diff HEAD`

## Instructions
- Flag correctness bugs first, style second.
- Check for missing tests on changed behaviour.
- Call out any security-sensitive change explicitly.
"""

COMMAND_FIX_ISSUE = """\
Fix issue #$ARGUMENTS.

## Instructions
- Read the issue description and reproduce the problem first.
- Write a failing test that captures the bug.
- Implement the smallest fix that makes the test pass.
- Summarise the root cause in one paragraph.
"""

SKILL_MD = """\
---
name: security-review
description: Audit code changes for security issues such as injection,
  secrets in code, unsafe deserialisation, and missing input validation.
  Use when the user asks for a security review or mentions vulnerabilities.
---

# Security review

Work through the checklist in DETAILED_GUIDE.md and report findings
grouped by severity (high / medium / low), each with file and line.
"""

SKILL_GUIDE = """\
# Detailed security checklist

1. Input handling: injection (SQL, shell, path), unvalidated payloads.
2. Secrets: hard-coded keys, tokens or passwords; `.env` files in git.
3. Deserialisation: `pickle`, `eval`, `exec` on external data.
4. Filesystem: writes outside the project root, world-writable files.
5. Dependencies: known-vulnerable pins in requirements files.
"""

AGENT_CODE_REVIEWER = """\
---
description: Reviews code for correctness, style, and security issues.
  Read-only; reports findings without modifying files.
tools: Read, Grep, Glob
model: haiku
---

You are a meticulous code reviewer. Explore the relevant files, then
report findings ordered by severity. Never modify files. For each
finding give the file path, the line, why it matters, and a suggested
fix. Keep the final report under 40 lines.
"""

GITIGNORE_ENTRIES = [
    "CLAUDE.local.md",
    ".claude/settings.local.json",
]

# relative path -> content
TEMPLATES = {
    "CLAUDE.md": CLAUDE_MD,
    "CLAUDE.local.md": CLAUDE_LOCAL_MD,
    ".claude/settings.json": SETTINGS_JSON,
    ".claude/settings.local.json": SETTINGS_LOCAL_JSON,
    ".claude/rules/api-conventions.md": RULE_API,
    ".claude/rules/testing.md": RULE_TESTING,
    ".claude/commands/review.md": COMMAND_REVIEW,
    ".claude/commands/fix-issue.md": COMMAND_FIX_ISSUE,
    ".claude/skills/security-review/SKILL.md": SKILL_MD,
    ".claude/skills/security-review/DETAILED_GUIDE.md": SKILL_GUIDE,
    ".claude/agents/code-reviewer.md": AGENT_CODE_REVIEWER,
}


def scaffold(target: Path, project_name: str, force: bool = False) -> list[str]:
    """Write the scaffold into ``target``. Returns list of created paths."""
    created: list[str] = []
    module = project_name.replace("-", "_")
    for rel, content in TEMPLATES.items():
        path = target / rel
        if path.exists() and not force:
            created.append(f"skip (exists): {rel}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        rendered = content.format(name=project_name, module=module) if "{" in content and rel.endswith("CLAUDE.md") else content
        path.write_text(rendered, encoding="utf-8")
        created.append(f"wrote: {rel}")

    created.append(_ensure_gitignore(target))
    return created


def _ensure_gitignore(target: Path) -> str:
    """Make sure personal-override files are gitignored."""
    gi = target / ".gitignore"
    existing = gi.read_text(encoding="utf-8") if gi.exists() else ""
    missing = [e for e in GITIGNORE_ENTRIES if e not in existing.splitlines()]
    if not missing:
        return "ok: .gitignore already covers local override files"
    block = "\n".join(missing)
    prefix = existing.rstrip("\n") + "\n" if existing else ""
    gi.write_text(prefix + "# personal Claude Code overrides\n" + block + "\n", encoding="utf-8")
    return f"updated: .gitignore (+{len(missing)} entries)"
