"""Command-line entry point for the .claude scaffold generator/validator.

Usage:
    python cli.py init <target-dir> [--name PROJECT] [--force]
    python cli.py validate <target-dir>
    python cli.py demo            # init into ./demo-project, then validate
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from generator import scaffold
from validator import validate


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.target)
    target.mkdir(parents=True, exist_ok=True)
    name = args.name or target.resolve().name
    for line in scaffold(target, name, force=args.force):
        print(line)
    print(f"\nScaffold ready in {target}. Run: python cli.py validate {target}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    target = Path(args.target)
    if not target.is_dir():
        print(f"error: {target} is not a directory", file=sys.stderr)
        return 2
    report = validate(target)
    print(report.render())
    return 1 if report.errors else 0


def cmd_demo(_args: argparse.Namespace) -> int:
    target = Path("demo-project")
    target.mkdir(exist_ok=True)
    print(f"== init {target} ==")
    for line in scaffold(target, "demo-project", force=True):
        print(line)
    print(f"\n== validate {target} ==")
    report = validate(target)
    print(report.render())
    return 1 if report.errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dot-claude-scaffold",
        description="Generate and validate a project .claude/ layout.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="write a scaffold into a directory")
    p_init.add_argument("target", help="project directory")
    p_init.add_argument("--name", help="project name (default: dir name)")
    p_init.add_argument("--force", action="store_true",
                        help="overwrite existing files")
    p_init.set_defaults(func=cmd_init)

    p_val = sub.add_parser("validate", help="lint an existing layout")
    p_val.add_argument("target", help="project directory")
    p_val.set_defaults(func=cmd_validate)

    p_demo = sub.add_parser("demo", help="init + validate ./demo-project")
    p_demo.set_defaults(func=cmd_demo)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
