from aibi_toolkit.report import generate_report, write_report

MODEL = {
    "tables": [
        {"name": "Sales", "measures": [{"name": "Total", "formatString": "#,0"}],
         "columns": [{"name": "A"}]},
        {"name": "Empty", "columns": []},
    ],
    "relationships": [{"fromTable": "Sales", "toTable": "Empty", "isActive": False}],
}


def test_report_sections():
    r = generate_report(MODEL)
    for h in ("# Model Audit Report", "## Overview", "## Measure findings",
              "## Table findings", "## Relationship findings"):
        assert h in r


def test_write_report(tmp_path):
    p = tmp_path / "report.md"
    write_report(MODEL, p)
    assert p.exists()


def test_generate_report_filters_measure_categories():
    from aibi_toolkit.report import generate_report

    model = {
        "tables": [{"name": "Sales", "measures": [{"name": "Dup"}, {"name": "Dup"}]}]
    }
    filtered = generate_report(model, rule_names=["MISSING_FORMAT"])
    assert "missing_format" in filtered
    assert "duplicate_names" not in filtered
    full = generate_report(model)
    assert "duplicate_names" in full


def test_report_rule_filter_unknown_names():
    import pytest

    from aibi_toolkit.report import generate_report

    with pytest.raises(ValueError, match="unknown audit rule nope"):
        generate_report(MODEL, rule_names=["nope"])
