from __future__ import annotations

from typing import Any

from .metadata import Model

"""Profile a model's expression complexity and weight."""

import re

EXPRESSION_WEIGHTS = {
    None: 0,
    "": 0,
}

_NON_CODE_RE = re.compile(
    r'"(?:[^"]|"")*"'                  # string literal
    r"|'(?:[^']|'')*'"                    # quoted table name
    r"|\[[^\]]*(?:\]\][^\]]*)*\]"      # bracketed column
    r"|//[^\n]*|--[^\n]*"                 # line comments
    r"|/\*.*?\*/",                       # block comment
    re.DOTALL,
)


def _code_only(expression: str) -> str:
    """Blank literals and comments so keyword counts see only code."""
    return _NON_CODE_RE.sub(lambda match: " " * len(match.group(0)), expression)


def expression_weight(expression: str) -> int:
    """Rough complexity score for a DAX expression."""
    if not isinstance(expression, str) or not expression:
        return 0
    code = _code_only(expression)
    return (
        1
        + len(re.findall(r"\bCALCULATE\s*\(", code, re.IGNORECASE))
        + len(re.findall(r"\bFILTER\s*\(", code, re.IGNORECASE))
        + len(re.findall(r"\bVAR\b", code, re.IGNORECASE))
        + len(re.findall(r"\bRETURN\b", code, re.IGNORECASE))
    )


def profile_model(model: Model) -> dict[str, Any]:
    """Aggregate complexity stats across all measures."""
    from .metadata import list_measures
    measures = list_measures(model)
    weights = sorted(expression_weight(m.get("expression", "")) for m in measures)
    if not weights:
        return {"count": 0, "max": 0, "avg": 0, "heavy": []}
    avg = round(sum(weights) / len(weights), 1)
    from .metadata import name_of
    heavy = [
        name_of(m) for m in measures
        if expression_weight(m.get("expression", "")) >= 5
    ]
    return {"count": len(weights), "max": weights[-1], "avg": avg, "heavy": heavy}


def heavy_meaning_change(model: Model) -> dict[str, Any]:
    """Profile with a stricter 'heavy' threshold for reports."""
    from .metadata import list_measures, name_of
    measures = list_measures(model)
    heavy: list[dict[str, Any]] = [
        {"name": name_of(m), "weight": expression_weight(m.get("expression", ""))}
        for m in measures
    ]
    heavy.sort(key=lambda x: -x["weight"])
    return {"top5": heavy[:5], "worst": heavy[0]["weight"] if heavy else 0}


def weight_tier(weight: int) -> str:
    """Classify a weight into light/medium/heavy for display."""
    if weight <= 2:
        return "light"
    if weight <= 5:
        return "medium"
    return "heavy"
