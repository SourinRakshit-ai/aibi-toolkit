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


def test_report_includes_a_rule_appendix():
    from aibi_toolkit.report import generate_report

    report = generate_report(MODEL)
    assert "## Rule appendix" in report
    appendix = report.split("## Rule appendix", 1)[1]
    for rule in ("missing_format", "duplicate_names", "long_names",
                 "empty", "bad_names", "orphan_tables",
                 "inactive", "bidirectional", "missing_cardinality"):
        assert rule in appendix


def test_report_rule_filter_limits_appendix_measure_rules():
    from aibi_toolkit.report import generate_report

    filtered = generate_report(MODEL, rule_names=["missing_format"])
    appendix = filtered.split("## Rule appendix", 1)[1]
    assert "missing_format" in appendix
    assert "duplicate_names" not in appendix
    assert "orphan_tables" in appendix
