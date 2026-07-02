"""Minimal YAML-frontmatter parser (stdlib only).

Supports the small subset of YAML that Claude Code configuration files
actually use in their frontmatter blocks:

    ---
    name: security-review
    description: Audit code changes for security issues.
    tools: Read, Grep, Glob
    paths:
      - "src/api/**"
      - "src/handlers/**"
    ---

Handled forms:
  * ``key: scalar``
  * ``key: [a, b, c]``      (inline list)
  * ``key:`` followed by ``- item`` lines (block list)

Anything fancier is out of scope on purpose; a full YAML parser would
add a dependency for no benefit here.
"""

from __future__ import annotations


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _parse_inline_list(value: str) -> list[str]:
    inner = value.strip()[1:-1]
    if not inner.strip():
        return []
    return [_strip_quotes(part) for part in inner.split(",")]


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Split ``text`` into (frontmatter dict, body).

    Returns ``({}, text)`` when no frontmatter block is present or the
    block is malformed (missing closing ``---``).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text

    data: dict = {}
    current_list_key: str | None = None
    for raw in lines[1:end]:
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        stripped = raw.strip()
        if stripped.startswith("- ") or stripped == "-":
            if current_list_key is None:
                continue  # stray list item; ignore
            item = _strip_quotes(stripped[1:].strip())
            data[current_list_key].append(item)
            continue
        if ":" not in stripped:
            continue  # not a key: value line; ignore
        key, _, value = stripped.partition(":")
        key = key.strip()
        value = value.strip()
        if not value:
            data[key] = []
            current_list_key = key
        elif value.startswith("[") and value.endswith("]"):
            data[key] = _parse_inline_list(value)
            current_list_key = None
        else:
            data[key] = _strip_quotes(value)
            current_list_key = None

    body = "\n".join(lines[end + 1 :])
    return data, body


def as_list(value) -> list[str]:
    """Normalise a frontmatter value to a list of strings.

    ``tools: Read, Grep, Glob`` parses as one comma separated scalar;
    callers that expect a list can normalise through this helper.
    """
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in str(value).split(",") if part.strip()]
