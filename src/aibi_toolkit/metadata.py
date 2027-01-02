"""Load and inspect semantic-model metadata dumps (TMDL-exported JSON or TMDL folders)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

Model = dict[str, Any]
Measure = dict[str, Any]
Table = dict[str, Any]


def name_of(item: dict[str, Any]) -> str:
    """The item's name, or `?` for a nameless table, column or measure.

    Partial and hand-edited dumps may omit `name`; every helper reads
    names through this one function so they all degrade the same way.
    """
    return str(item.get("name", "?"))


def _check_list_of_objects(owner: str, key: str, value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise TypeError(f"{owner}{key} must be a list")
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise TypeError(f"{owner}{key}[{index}] must be an object")
    return value


def validate_model(data: object) -> Model:
    """Check a model dump's shape; raise TypeError naming the first bad part.

    The top level must be an object. A present `tables`, per-table
    `columns` / `measures`, and `relationships` must each be a list of
    objects. Missing keys are fine (partial dumps are legal); wrong
    types are input errors with a path like `tables[0].measures`.
    """
    if not isinstance(data, dict):
        raise TypeError("model dump must be a JSON object")
    if "tables" in data:
        tables = _check_list_of_objects("", "tables", data["tables"])
        for t_index, table in enumerate(tables):
            for key in ("columns", "measures"):
                if key in table:
                    _check_list_of_objects(f"tables[{t_index}].", key, table[key])
    if "relationships" in data:
        _check_list_of_objects("", "relationships", data["relationships"])
    return data


def load_model(path: str) -> Model:
    """Load a model from disk.

    Accepts either a `Model` JSON dump or a `.pbip`-style TMDL directory
    (root, `*.Dataset`, or the `definition/` folder). Both produce the same
    shared dict, so every command works on either.
    """
    p = Path(path)
    if p.is_dir():
        from .tmdl import load_pbip
        return load_pbip(p)
    return validate_model(json.loads(p.read_text(encoding="utf-8-sig")))


def list_tables(model: Model) -> list[str]:
    """Return all table names in the model."""
    return [name_of(t) for t in model.get("tables", [])]


def list_measures(model: Model, table: str | None = None) -> list[Measure]:
    """List measures, optionally filtered to one table."""
    out: list[Measure] = []
    for t in model.get("tables", []):
        if table and name_of(t).lower() != table.lower():
            continue
        for m in t.get("measures", []):
            out.append({**m, "table": name_of(t)})
    return out


def model_summary(model: Model) -> dict[str, int]:
    """High-level counts for a quick model health glance."""
    tables = model.get("tables", [])
    return {
        "tables": len(tables),
        "measures": sum(len(t.get("measures", [])) for t in tables),
        "columns": sum(len(t.get("columns", [])) for t in tables),
        "relationships": len(model.get("relationships", [])),
    }


def measures_missing_format(model: Model) -> list[str]:
    """Names of measures with no `formatString` set."""
    return [
        name_of(m)
        for t in model.get("tables", [])
        for m in t.get("measures", [])
        if not m.get("formatString")
    ]


def find_unused_measures(model: Model) -> list[str]:
    """Deprecated alias for `measures_missing_format`.

    The old name suggested dead-code detection, but the function has
    always checked format strings; callers that want the real meaning
    should use `measures_missing_format`.
    """
    return measures_missing_format(model)


def count_standalone_measures(model: Model) -> int:
    """Measures that live on tables with no columns (helper/measure tables)."""
    return sum(
        len(t.get("measures", []))
        for t in model.get("tables", [])
        if not t.get("columns")
    )


def _is_flag(value: object) -> bool:
    """Interpret boolean model flags, accepting strings hand-edited dumps use."""
    if isinstance(value, str):
        return value.strip().lower() not in {"false", "0", "no", ""}
    return bool(value)


def _is_active(value: object) -> bool:
    """Interpret `isActive`, accepting the strings hand-edited dumps use."""
    return _is_flag(value)


def relationships(model: Model) -> list[dict[str, Any]]:
    """List model relationships in a readable form."""
    return [
        {
            "from": r.get("fromTable"),
            "to": r.get("toTable"),
            "active": _is_active(r.get("isActive", True)),
        }
        for r in model.get("relationships", [])
    ]


def hidden_objects(model: Model) -> list[str]:
    """List objects marked hidden in the model."""
    out: list[str] = []
    for t in model.get("tables", []):
        if _is_flag(t.get("isHidden")):
            out.append(f"table:{name_of(t)}")
        out.extend(f"column:{name_of(c)}" for c in t.get("columns", []) if _is_flag(c.get("isHidden")))
        out.extend(f"measure:{name_of(m)}" for m in t.get("measures", []) if _is_flag(m.get("isHidden")))
    return out


def calculated_columns(model: Model) -> list[dict[str, Any]]:
    """List calculated columns with their expressions."""
    return [
        {"table": name_of(t), "name": name_of(c), "expression": c.get("expression", "")}
        for t in model.get("tables", [])
        for c in t.get("columns", [])
        if c.get("type") == "calculated"
    ]
