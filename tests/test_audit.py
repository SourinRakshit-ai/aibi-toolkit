from aibi_toolkit.audit import audit_measures, audit_score

MODEL = {
    "tables": [
        {
            "name": "Sales",
            "measures": [
                {"name": "Total", "formatString": "#,0"},
                {"name": "total"},
                {"name": "x" * 70},
            ],
        }
    ]
}


def test_audit_measures():
    f = audit_measures(MODEL)
    assert "total" in f["duplicate_names"]
    assert "Total" not in f["missing_format"]
    assert f["long_names"]


def test_audit_score():
    assert 0 <= audit_score(MODEL) <= 100


def test_audit_tables_flags_stray_and_repeated_internal_whitespace():
    from aibi_toolkit.audit import audit_tables

    model = {"tables": [
        {"name": "Good Table", "columns": [{"name": "c"}]},
        {"name": "A\tB", "columns": [{"name": "c"}]},
        {"name": "C\nD", "columns": [{"name": "c"}]},
        {"name": "E\u00a0F", "columns": [{"name": "c"}]},
        {"name": "G  H", "columns": [{"name": "c"}]},
        {"name": " padded ", "columns": [{"name": "c"}]},
    ]}
    assert audit_tables(model)["bad_names"] == [
        "A\tB", "C\nD", "E\u00a0F", "G  H", " padded ",
    ]
