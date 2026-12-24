from __future__ import annotations

import re
from typing import Any

from .metadata import Model

"""Automatic naming fixes for semantic-model dumps."""


def fix_measure_name(name: str) -> str:
    """Turn a raw measure name into a display-safe one."""
    from .naming import strip_numbers, to_display_name
    return truncate(to_display_name(strip_numbers(name)), 64)


def truncate(name: str, limit: int = 64) -> str:
    """Truncate without trailing separators."""
    if limit < 0:
        raise ValueError(f"limit must be non-negative, got {limit}")
    out = name[:limit].rstrip()
    while out and out[-1] in "-_ ":
        out = out[:-1].rstrip()
    return out


_EXPRESSION_NOISE_RE = re.compile(
    r'"(?:[^"]|"")*"|/\*.*?\*/|//[^\n]*|--[^\n]*',
    re.DOTALL,
)


def suggest_format(expression: str) -> str:
    """Suggest a format string from a measure expression."""
    from .naming import expand_abbreviations
    code = _EXPRESSION_NOISE_RE.sub(" ", expression)
    lowered = code.lower()
    if re.search(r"\b(?:divide|distinctcount|countrows|counta?x?|countblank)\s*\(", lowered):
        return "#,0"
    if "%" in expand_abbreviations(lowered)[:40]:
        return "0.0%"
    return "$#,0.00"


_REFERENCE_RE = re.compile(
    r'"(?:[^"]|"")*"'
    r"|//[^\n]*|--[^\n]*"
    r"|/\*.*?\*/"
    r"|(?P<table>'(?:[^']|'')*'|\w+)?\[(?P<name>(?:[^\]]|\]\])*)\]",
    re.DOTALL,
)


def _rewrite_references(
    expression: str,
    own_table: str,
    columns: dict[str, set[str]],
    renamed: dict[str, dict[str, str]],
) -> str:
    """Point `[Old]` and `Table[Old]` measure references at their new names.

    `renamed` maps a lowercased old name to {lowercased table: new name}.
    Strings and comments are left alone, and a reference that names a
    column of its table is a column reference, not a measure reference.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group("name")
        if name is None:
            return match.group(0)
        entries = renamed.get(name.replace("]]", "]").lower())
        if not entries:
            return match.group(0)
        qualifier = match.group("table")
        if qualifier is None:
            if name.replace("]]", "]").lower() in columns.get(own_table, ()):
                return match.group(0)
            if len(entries) == 1:
                new = next(iter(entries.values()))
            elif own_table in entries:
                new = entries[own_table]
            else:
                return match.group(0)
        else:
            table = qualifier[1:-1].replace("''", "'") if qualifier.startswith("'") else qualifier
            if table.lower() not in entries or name.replace("]]", "]").lower() in columns.get(
                table.lower(), ()
            ):
                return match.group(0)
            new = entries[table.lower()]
        return f"{qualifier or ''}[{new.replace(']', ']]')}]"

    return _REFERENCE_RE.sub(replace, expression)


def autofix_model(model: Model) -> dict[str, Any]:
    """Apply non-destructive fixes; returns a change log.

    A rename that would give a measure the same (case-insensitive) name
    as another measure in its table is skipped and reported under
    `skipped`, so distinct measures never collapse into duplicates.
    """
    changes: list[str] = []
    skipped: list[str] = []
    renamed: dict[str, dict[str, str]] = {}
    for t in model.get("tables", []):
        measures = t.get("measures", [])
        for m in measures:
            if "name" in m:
                fixed = fix_measure_name(str(m["name"]))
                if not fixed:
                    if m["name"]:
                        skipped.append(f"measure '{m['name']}' kept: the fixed name would be empty")
                elif fixed != m["name"]:
                    taken = {
                        str(other["name"]).lower()
                        for other in measures
                        if other is not m and "name" in other
                    }
                    if fixed.lower() in taken:
                        skipped.append(
                            f"measure '{m['name']}' kept: '{fixed}' is already used in this table"
                        )
                    else:
                        changes.append(f"measure '{m['name']}' -> '{fixed}'")
                        renamed.setdefault(str(m["name"]).lower(), {})[
                            str(t.get("name", "")).lower()
                        ] = fixed
                        m["name"] = fixed
            if not m.get("formatString"):
                m["formatString"] = suggest_format(str(m.get("expression") or ""))
                changes.append(f"format for '{m.get('name', '?')}' -> {m['formatString']}")
    if renamed:
        columns = {
            str(t.get("name", "")).lower(): {str(c.get("name", "")).lower() for c in t.get("columns", [])}
            for t in model.get("tables", [])
        }
        for t in model.get("tables", []):
            table_key = str(t.get("name", "")).lower()
            for m in t.get("measures", []):
                expression = m.get("expression")
                if not isinstance(expression, str):
                    continue
                updated = _rewrite_references(expression, table_key, columns, renamed)
                if updated != expression:
                    m["expression"] = updated
                    changes.append(f"references in '{m.get('name', '?')}' updated to renamed measures")
    return {"changes": changes, "count": len(changes), "skipped": skipped}
