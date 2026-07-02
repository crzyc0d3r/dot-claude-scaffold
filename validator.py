"""Validate a project's ``.claude/`` layout against practical rules.

Checks performed:

  CLAUDE.md        exists, non-empty, and stays under the 200-line budget
                   (long instruction files measurably hurt adherence).
  settings.json    parses as JSON, declares $schema, has permissions
                   allow/deny lists, and denies the usual foot-guns
                   (recursive deletes, raw network calls, .env reads).
  commands/        every file is markdown, non-empty; reports the derived
                   slash-command name (/project:<stem>).
  rules/           frontmatter, when present, only path-scopes via a
                   ``paths`` list of glob strings.
  skills/          every skill is a directory holding SKILL.md whose
                   frontmatter has ``name`` and ``description``.
  agents/          every agent file has a description, a ``tools`` list
                   drawn from known tool names, and (optionally) a model;
                   warns when a "reviewer"/"auditor" agent gets write tools.
  .gitignore       personal override files are actually ignored.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from frontmatter import as_list, parse_frontmatter

MAX_CLAUDE_MD_LINES = 200
KNOWN_TOOLS = {
    "Read", "Write", "Edit", "Glob", "Grep", "Bash",
    "WebFetch", "WebSearch", "Task", "NotebookEdit",
}
READ_ONLY_HINTS = ("review", "audit", "inspect", "explore")
WRITE_TOOLS = {"Write", "Edit", "Bash", "NotebookEdit"}
DENY_EXPECTATIONS = {
    "recursive delete": ("rm -rf",),
    "raw network access": ("curl", "wget"),
    "secret files": (".env", "secrets"),
}
LOCAL_FILES = ("CLAUDE.local.md", ".claude/settings.local.json")


@dataclass
class Finding:
    level: str  # "ERROR" | "WARN" | "OK"
    message: str


class Report:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def add(self, level: str, message: str) -> None:
        self.findings.append(Finding(level, message))

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.level == "ERROR")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.level == "WARN")

    def render(self) -> str:
        lines = [f"[{f.level:5}] {f.message}" for f in self.findings]
        lines.append("")
        lines.append(f"{self.errors} error(s), {self.warnings} warning(s)")
        return "\n".join(lines)


def validate(target: Path) -> Report:
    report = Report()
    _check_claude_md(target, report)
    _check_settings(target, report)
    _check_commands(target, report)
    _check_rules(target, report)
    _check_skills(target, report)
    _check_agents(target, report)
    _check_gitignore(target, report)
    return report


def _check_claude_md(target: Path, report: Report) -> None:
    path = target / "CLAUDE.md"
    if not path.exists():
        report.add("ERROR", "CLAUDE.md missing at project root")
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    if not any(line.strip() for line in lines):
        report.add("ERROR", "CLAUDE.md is empty")
        return
    if len(lines) > MAX_CLAUDE_MD_LINES:
        report.add(
            "WARN",
            f"CLAUDE.md has {len(lines)} lines (> {MAX_CLAUDE_MD_LINES}); "
            "consider splitting into .claude/rules/",
        )
    else:
        report.add("OK", f"CLAUDE.md present ({len(lines)} lines)")


def _check_settings(target: Path, report: Report) -> None:
    path = target / ".claude" / "settings.json"
    if not path.exists():
        report.add("ERROR", ".claude/settings.json missing")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("ERROR", f"settings.json is not valid JSON: {exc}")
        return
    if "$schema" not in data:
        report.add("WARN", "settings.json lacks $schema (no editor validation)")
    perms = data.get("permissions", {})
    allow = perms.get("allow")
    deny = perms.get("deny")
    if not isinstance(allow, list) or not allow:
        report.add("ERROR", "settings.json permissions.allow missing or empty")
    else:
        report.add("OK", f"settings.json allow list: {len(allow)} rules")
    if not isinstance(deny, list) or not deny:
        report.add("ERROR", "settings.json permissions.deny missing or empty")
        return
    joined = " ".join(deny)
    for concern, needles in DENY_EXPECTATIONS.items():
        if not any(n in joined for n in needles):
            report.add("WARN", f"deny list does not cover {concern} "
                               f"(expected one of {needles})")
    report.add("OK", f"settings.json deny list: {len(deny)} rules")


def _check_commands(target: Path, report: Report) -> None:
    folder = target / ".claude" / "commands"
    if not folder.is_dir():
        report.add("WARN", ".claude/commands/ missing (no custom slash commands)")
        return
    files = sorted(folder.glob("*.md"))
    if not files:
        report.add("WARN", ".claude/commands/ is empty")
        return
    for f in files:
        if not f.read_text(encoding="utf-8").strip():
            report.add("ERROR", f"command {f.name} is empty")
        else:
            report.add("OK", f"command {f.name} -> /project:{f.stem}")


def _check_rules(target: Path, report: Report) -> None:
    folder = target / ".claude" / "rules"
    if not folder.is_dir():
        report.add("OK", "no .claude/rules/ folder (fine for small projects)")
        return
    for f in sorted(folder.glob("*.md")):
        meta, _body = parse_frontmatter(f.read_text(encoding="utf-8"))
        if "paths" in meta:
            paths = meta["paths"]
            if not isinstance(paths, list) or not paths:
                report.add("ERROR", f"rule {f.name}: 'paths' must be a "
                                    "non-empty list of glob strings")
            else:
                report.add("OK", f"rule {f.name} scoped to {paths}")
        else:
            report.add("OK", f"rule {f.name} loads unconditionally")


def _check_skills(target: Path, report: Report) -> None:
    folder = target / ".claude" / "skills"
    if not folder.is_dir():
        report.add("OK", "no .claude/skills/ folder (fine)")
        return
    for entry in sorted(folder.iterdir()):
        if not entry.is_dir():
            report.add("WARN", f"skills/{entry.name} is a file; skills must "
                               "be directories containing SKILL.md")
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.exists():
            report.add("ERROR", f"skill {entry.name} lacks SKILL.md")
            continue
        meta, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        missing = [k for k in ("name", "description") if not meta.get(k)]
        if missing:
            report.add("ERROR", f"skill {entry.name}: SKILL.md frontmatter "
                                f"missing {missing}")
        else:
            report.add("OK", f"skill {entry.name} ({meta['name']}) valid")


def _check_agents(target: Path, report: Report) -> None:
    folder = target / ".claude" / "agents"
    if not folder.is_dir():
        report.add("OK", "no .claude/agents/ folder (fine)")
        return
    for f in sorted(folder.glob("*.md")):
        meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
        if not meta.get("description"):
            report.add("ERROR", f"agent {f.name}: frontmatter missing description")
        tools = as_list(meta.get("tools"))
        unknown = [t for t in tools if t.split("(")[0] not in KNOWN_TOOLS]
        if unknown:
            report.add("WARN", f"agent {f.name}: unknown tools {unknown}")
        if any(h in f.stem.lower() for h in READ_ONLY_HINTS):
            grants_write = [t for t in tools if t.split("(")[0] in WRITE_TOOLS]
            if grants_write:
                report.add("WARN", f"agent {f.name} looks read-only by name "
                                   f"but is granted {grants_write}")
        if not body.strip():
            report.add("ERROR", f"agent {f.name}: empty system prompt body")
        if meta.get("description") and body.strip():
            report.add("OK", f"agent {f.name} valid "
                             f"(tools={tools or 'all'}, model={meta.get('model', 'inherit')})")


def _check_gitignore(target: Path, report: Report) -> None:
    gi = target / ".gitignore"
    ignored = gi.read_text(encoding="utf-8").splitlines() if gi.exists() else []
    for local in LOCAL_FILES:
        if (target / local).exists() and local not in ignored:
            report.add("WARN", f"{local} exists but is not in .gitignore; "
                               "personal overrides should never be committed")
        elif local in ignored:
            report.add("OK", f"{local} is gitignored")
