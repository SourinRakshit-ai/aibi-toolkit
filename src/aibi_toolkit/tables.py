from __future__ import annotations

from typing import Any

"""Plain-text table rendering for CLI output."""


def _md_cell(value: object) -> str:
    """Escape a pipe and flatten line breaks so GFM keeps one cell per value."""
    text = str(value).replace("|", "\\|")
    return text.replace("\r\n", "<br>").replace("\n", "<br>").replace("\r", "<br>")


def markdown_table(rows: list[dict[str, Any]], columns: list[str] | None = None) -> str:
    """Render rows as a GitHub-flavored markdown table."""
    if not rows:
        return ""
    columns = columns or list(rows[0].keys())
    widths = [
        max(len(_md_cell(c)), *(len(_md_cell(r.get(c, ""))) for r in rows))
        for c in columns
    ]
    header = "| " + " | ".join(_md_cell(c).ljust(w) for c, w in zip(columns, widths)) + " |"
    sep = "| " + " | ".join("-" * w for w in widths) + " |"
    body = [
        "| " + " | ".join(_md_cell(r.get(c, "")).ljust(w) for c, w in zip(columns, widths)) + " |"
        for r in rows
    ]
    return "\n".join([header, sep, *body])


def align_column(rows: list[dict[str, Any]], column: str, right: bool = False) -> list[dict[str, Any]]:
    """Pad a column's values for aligned plain-text output."""
    width = max((len(str(r.get(column, ""))) for r in rows), default=0)
    return [
        {**r, column: str(r.get(column, "")).rjust(width) if right else str(r.get(column, "")).ljust(width)}
        for r in rows
    ]


def plain_table(rows: list[dict[str, Any]], columns: list[str] | None = None) -> str:
    """Render rows as a bordered plain-text table for terminals."""
    if not rows:
        return ""
    columns = columns or list(rows[0].keys())
    widths = [max(len(str(c)), *(len(str(r.get(c, ""))) for r in rows)) for c in columns]
    header = " ".join(str(c).ljust(w) for c, w in zip(columns, widths))
    sep = "-" * len(header)
    lines = [header, sep]
    for r in rows:
        lines.append(" ".join(str(r.get(c, "")).ljust(w) for c, w in zip(columns, widths)))
    return "\n".join(lines)
