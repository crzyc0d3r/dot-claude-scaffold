# dot-claude-scaffold

A generator and linter for the `.claude/` configuration layout that
[Claude Code](https://docs.anthropic.com/en/docs/claude-code) reads from a
project. One command writes a complete, working scaffold — instruction
files, modular rules, custom slash commands, a skill package, a
restricted subagent, and a permissions policy — and a second command
validates any existing layout against practical rules.

## Why

The `.claude/` folder is the control center for how an AI coding agent
behaves in a repository, yet most projects either don't have one or
accumulate a sprawling, inconsistent one. Two failure modes dominate:

1. **The 300-line CLAUDE.md nobody maintains.** Instruction adherence
   drops as the file grows; rules belong in small, path-scoped files.
2. **Missing guardrails.** Without an explicit deny list, nothing stops
   an agent from reading `.env` or running a recursive delete.

This tool encodes the layout's conventions as executable checks instead
of tribal knowledge: generate a known-good starting point, then keep it
honest with `validate` in CI.

## What gets generated

```
<project>/
├── CLAUDE.md                          # <200-line project instructions
├── CLAUDE.local.md                    # personal overrides (gitignored)
├── .gitignore                         # updated to ignore local overrides
└── .claude/
    ├── settings.json                  # allow/deny permission policy
    ├── settings.local.json            # personal permission overrides (gitignored)
    ├── rules/
    │   ├── api-conventions.md         # path-scoped via `paths:` frontmatter
    │   └── testing.md                 # loads unconditionally
    ├── commands/
    │   ├── review.md                  # /project:review — embeds `git diff` via !`...`
    │   └── fix-issue.md               # /project:fix-issue — takes $ARGUMENTS
    ├── skills/
    │   └── security-review/
    │       ├── SKILL.md               # frontmatter: name + description (auto-invoke)
    │       └── DETAILED_GUIDE.md      # bundled supporting file
    └── agents/
        └── code-reviewer.md           # read-only subagent (tools: Read, Grep, Glob)
```

## Code map

| File | Role |
| --- | --- |
| `cli.py` | Entry point: `init`, `validate`, `demo` subcommands |
| `generator.py` | All file templates + scaffold writer + `.gitignore` updater |
| `validator.py` | Layout linter: per-component checks producing OK/WARN/ERROR findings |
| `frontmatter.py` | Dependency-free parser for the tiny YAML subset frontmatter uses |

## How the pieces fit

```mermaid
flowchart LR
    CLI[cli.py] -->|init| GEN[generator.py<br/>templates]
    CLI -->|validate| VAL[validator.py]
    GEN -->|writes| FS[(project dir<br/>CLAUDE.md + .claude/)]
    VAL -->|reads| FS
    VAL --> FM[frontmatter.py]
    VAL -->|report| OUT[OK / WARN / ERROR<br/>exit code]
```

## Validation rules

- `CLAUDE.md` exists, is non-empty, and stays under 200 lines (warn above).
- `settings.json` parses, declares `$schema`, and has non-empty
  `permissions.allow` / `permissions.deny`; warns when the deny list does
  not cover recursive deletes, raw network commands, or secret files.
- Every command file is non-empty; the report shows the derived
  `/project:<name>` slash command.
- Rule files with a `paths:` frontmatter key must give a non-empty list.
- Every skill is a directory whose `SKILL.md` frontmatter has `name`
  and `description` (that description is what enables auto-invocation).
- Agents need a description and a body; unknown tool names warn, and an
  agent named like a reviewer/auditor that is granted write tools warns.
- `CLAUDE.local.md` / `settings.local.json`, if present, must be gitignored.

## Run it

```bash
# generate a scaffold and immediately lint it
python cli.py demo

# scaffold into your own project
python cli.py init path/to/my-project --name my-project

# lint any existing layout (exit code 1 on errors, so it works in CI)
python cli.py validate path/to/my-project
```

Requires Python 3.10+. No third-party dependencies.

## Notes

- The generated permission policy is a starting point: allow your build,
  test, and read-only git commands; deny destructive shell, raw network
  access, and secret files; everything else falls into ask-first territory.
- A parallel, user-global layout exists at `~/.claude/` (personal
  `CLAUDE.md`, `commands/`, `skills/`, `agents/`, session memory). This
  tool deliberately only manages the project-level folder — the part a
  team commits and shares.
