"""SARIF 2.1.0 documents for CI code scanning of DAX measures."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from . import __version__
from .lint import RULES, lint_findings
from .metadata import Model

REPO_URL = "https://github.com/SourinRakshit-ai/aibi-toolkit"


def _escape(part: str) -> str:
    return part.replace("~", "~0").replace("/", "~1")


def _measure_pointers(model: Model) -> dict[tuple[str, str], list[tuple[str, set[str]]]]:
    """Map (table, measure) pairs to (RFC 6901 pointer, firing rules) per measure.

    Measures that share a name in one table get one entry each, in model
    order, so a finding can be matched to the measure that produced it.
    """
    out: dict[tuple[str, str], list[tuple[str, set[str]]]] = {}
    for table_index, table in enumerate(model.get("tables", [])):
        table_name = str(table.get("name", "?"))
        for measure_index, measure in enumerate(table.get("measures", [])):
            rules = {rule for rule, _ in lint_findings(str(measure.get("expression", "")))}
            out.setdefault((table_name, str(measure.get("name", "?"))), []).append(
                (f"#/tables/{table_index}/measures/{measure_index}", rules)
            )
    return out


def build_sarif(
    findings: list[tuple[str, str, str, str]],
    model_path: str,
    model: Model | None = None,
) -> dict[str, Any]:
    """One-run SARIF 2.1.0 document for `aibi lint --sarif`.

    Each finding is (table, measure, rule id, message). With a model the
    JSON Pointer fragment uses array indices, the only form that resolves
    against `tables[].measures[]`. Without a model it falls back to name
    segments with RFC 6901 escaping for callers that cannot resolve them.
    """
    pointers = _measure_pointers(model) if model is not None else {}
    results: list[dict[str, Any]] = []
    used: dict[tuple[str, str, str], int] = {}
    for table, measure, rule_id, message in findings:
        entries = pointers.get((table, measure), [])
        owners = [pointer for pointer, rules in entries if rule_id in rules] or [
            pointer for pointer, _ in entries
        ]
        pointer = None
        if owners:
            turn = used.get((table, measure, rule_id), 0)
            used[(table, measure, rule_id)] = turn + 1
            pointer = owners[min(turn, len(owners) - 1)]
        if pointer is None:
            pointer = (
                f"#/tables/{_escape(table)}/measures/{_escape(measure)}"
            )
        results.append(
            {
                "ruleId": rule_id,
                "level": "warning",
                "message": {"text": message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": f"{quote(model_path, safe='/:')}#{quote(pointer[1:], safe='/~')}"}
                        }
                    }
                ],
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "aibi-toolkit",
                        "version": __version__,
                        "informationUri": REPO_URL,
                        "rules": [
                            {
                                "id": rule.name,
                                "shortDescription": {"text": rule.message},
                            }
                            for rule in RULES
                        ],
                    }
                },
                "results": results,
            }
        ],
    }
