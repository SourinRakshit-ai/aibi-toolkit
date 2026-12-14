"""SARIF 2.1.0 documents for CI code scanning of DAX measures."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from . import __version__
from .lint import RULES
from .metadata import Model

REPO_URL = "https://github.com/SourinRakshit-ai/aibi-toolkit"


def _escape(part: str) -> str:
    return part.replace("~", "~0").replace("/", "~1")


def _measure_pointers(model: Model) -> dict[tuple[str, str], str]:
    """Map (table, measure) pairs to RFC 6901 pointers using array indices."""
    out: dict[tuple[str, str], str] = {}
    for table_index, table in enumerate(model.get("tables", [])):
        table_name = str(table.get("name", "?"))
        for measure_index, measure in enumerate(table.get("measures", [])):
            out[(table_name, str(measure.get("name", "?")))] = (
                f"#/tables/{table_index}/measures/{measure_index}"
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
    for table, measure, rule_id, message in findings:
        pointer = pointers.get((table, measure))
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
