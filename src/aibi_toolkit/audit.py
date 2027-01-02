from __future__ import annotations

import re

from .metadata import Model

"""Model hygiene audits for semantic models."""

from .metadata import list_measures, name_of


def audit_measures(model: Model) -> dict[str, list[str]]:
    """Run a measure hygiene audit and return findings by category."""
    measures = list_measures(model)
    findings: dict[str, list[str]] = {
        "missing_format": [],
        "duplicate_names": [],
        "long_names": [],
    }
    seen: set[str] = set()
    for m in measures:
        name = name_of(m)
        if not m.get("formatString"):
            findings["missing_format"].append(name)
        if name.lower() in seen:
            findings["duplicate_names"].append(name)
        seen.add(name.lower())
        if len(name) > 64:
            findings["long_names"].append(name)
    return findings

def score_from_findings(findings: dict[str, list[str]], measure_count: int) -> int:
    """Score 0-100 from a findings map and the number of measures."""
    if not measure_count:
        return 100
    problems = sum(len(v) for v in findings.values())
    return max(0, 100 - round(100 * problems / (2 * measure_count)))


def audit_score(model: Model) -> int:
    """Score 0-100 based on measure hygiene findings."""
    measures = list_measures(model)
    return score_from_findings(audit_measures(model), len(measures))

def audit_tables(model: Model) -> dict[str, list[str]]:
    """Table-level findings: name issues and empty tables."""
    out: dict[str, list[str]] = {"empty": [], "bad_names": []}
    for t in model.get("tables", []):
        name = name_of(t)
        if not t.get("columns") and not t.get("measures"):
            out["empty"].append(name)
        if name != name.strip() or re.search(r"\s{2,}|[^\S ]", name):
            out["bad_names"].append(name)
    return out
