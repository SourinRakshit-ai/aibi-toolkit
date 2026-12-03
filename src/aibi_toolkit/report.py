"""Generate a markdown audit report for a semantic model."""

from __future__ import annotations

from pathlib import Path

from .audit import audit_measures, audit_tables, score_from_findings
from .integrity import check_cardinality, check_relationships, orphan_tables
from .metadata import Model, list_measures, model_summary
from .tables import markdown_table

MEASURE_CATEGORIES = ("missing_format", "duplicate_names", "long_names")


def _selected_categories(rule_names: list[str] | None) -> list[str] | None:
    """Resolve repeated --rule names to measure-audit categories."""
    if not rule_names:
        return None
    known = {name.lower(): name for name in MEASURE_CATEGORIES}
    wanted = [name.strip().lower() for name in rule_names]
    unknown = [name for name in wanted if name not in known]
    if unknown:
        raise ValueError(
            f"unknown audit rule {', '.join(unknown)} — one of: "
            f"{', '.join(MEASURE_CATEGORIES)}"
        )
    return [known[name] for name in dict.fromkeys(wanted)]


def generate_report(
    model: Model,
    title: str = "Model Audit Report",
    rule_names: list[str] | None = None,
) -> str:
    """Build a markdown report, optionally limited to audit categories."""
    findings = audit_measures(model)
    selected = _selected_categories(rule_names)
    if selected is not None:
        findings = {name: findings[name] for name in selected}
    sections = [f"# {title}", ""]
    sections += _overview(model, findings)
    sections += _measure_findings(findings)
    sections += _table_findings(model)
    sections += _relationship_findings(model)
    return "\n".join(sections)


def _overview(model: Model, findings: dict[str, list[str]]) -> list[str]:
    s = model_summary(model)
    score = score_from_findings(findings, len(list_measures(model)))
    return [
        "## Overview",
        "",
        f"Score: **{score}/100**",
        "",
        f"- Tables: {s['tables']}",
        f"- Measures: {s['measures']}",
        f"- Columns: {s['columns']}",
        "",
    ]


def _measure_findings(f: dict[str, list[str]]) -> list[str]:
    rows: list[dict[str, object]] = [
        {"category": k, "count": len(v), "examples": ", ".join(v[:3])} for k, v in f.items() if v
    ]
    out = ["## Measure findings", ""]
    out += markdown_table(rows, columns=["category", "count", "examples"]).splitlines() if rows else ["No measure findings."]
    return out + [""]


def _table_findings(model: Model) -> list[str]:
    f = audit_tables(model)
    orphans = orphan_tables(model)
    out: list[str] = ["## Table findings", ""]
    if f["empty"]:
        out += [f"- Empty tables ({len(f['empty'])}): {', '.join(f['empty'][:5])}"]
    if f["bad_names"]:
        out += [f"- Bad table names: {', '.join(f['bad_names'][:5])}"]
    if orphans:
        out += [f"- Orphan tables: {', '.join(orphans[:5])}"]
    if not out[2:]:
        out += ["No table findings."]
    return out + [""]


def _relationship_findings(model: Model) -> list[str]:
    r = check_relationships(model)
    missing = check_cardinality(model)
    out: list[str] = [
        "## Relationship findings",
        "",
        f"- Inactive relationships: {len(r['inactive'])}",
        f"- Bidirectional filters: {len(r['bidirectional'])}",
        f"- Missing cardinality: {len(missing)}",
        "",
    ]
    return out


def write_report(
    model: Model,
    path: str | Path,
    title: str = "Model Audit Report",
    rule_names: list[str] | None = None,
) -> None:
    """Generate and write the report to a markdown file."""
    Path(path).write_text(generate_report(model, title, rule_names), encoding="utf-8")
