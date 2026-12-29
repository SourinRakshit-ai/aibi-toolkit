"""Model relationship integrity checks."""

from __future__ import annotations

from .metadata import Model, name_of


def _is_active(value: object) -> bool:
    """Interpret `isActive`, accepting the strings hand-edited dumps use."""
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "0", "no", ""}
    return bool(value)


def _is_bidirectional(value: object) -> bool:
    """True for `both` in any case and for TOM's `bothDirections`."""
    return isinstance(value, str) and value.strip().lower() in {"both", "bothdirections"}


def check_relationships(model: Model) -> dict[str, list[str]]:
    """Find inactive and bidirectional (many-to-many unsafe) relationships."""
    out: dict[str, list[str]] = {"inactive": [], "bidirectional": []}
    for r in model.get("relationships", []):
        label = f"{r.get('fromTable')} -> {r.get('toTable')}"
        if not _is_active(r.get("isActive", True)):
            out["inactive"].append(label)
        if _is_bidirectional(r.get("crossFilterDirection")):
            out["bidirectional"].append(label)
    return out


def check_cardinality(model: Model) -> list[str]:
    """Warn on relationships without declared cardinality."""
    return [
        f"{r.get('fromTable')} -> {r.get('toTable')}"
        for r in model.get("relationships", [])
        if not r.get("cardinality")
    ]


def _table_key(value: object) -> str:
    return value.lower() if isinstance(value, str) else ""


def orphan_tables(model: Model) -> list[str]:
    """Tables not connected to any relationship (case-insensitive names)."""
    rel_tables: set[str] = set()
    for r in model.get("relationships", []):
        rel_tables.add(_table_key(r.get("fromTable")))
        rel_tables.add(_table_key(r.get("toTable")))
    return [
        name_of(t) for t in model.get("tables", [])
        if name_of(t).lower() not in rel_tables and (t.get("columns") or t.get("measures"))
    ]


def role_playing_dimensions(model: Model) -> dict[str, list[str]]:
    """Detect a date/lookup table joined multiple times (case-insensitive names)."""
    counts: dict[str, list[str]] = {}
    names: dict[str, str] = {}
    for r in model.get("relationships", []):
        to_table = r.get("toTable")
        if not isinstance(to_table, str) or not to_table.strip():
            continue
        key = _table_key(to_table)
        names.setdefault(key, str(to_table))
        counts.setdefault(key, []).append(r.get("fromTable", "?"))
    return {names[key]: srcs for key, srcs in counts.items() if len(srcs) > 1}
