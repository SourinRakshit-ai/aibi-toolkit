from aibi_toolkit.sample import sample_csv, sample_model


def test_sample_model_deterministic():
    a = sample_model(seed=7)
    b = sample_model(seed=7)
    assert a == b


def test_sample_model_shape():
    m = sample_model(tables=3, measures_per_table=2)
    assert len(m["tables"]) == 3
    assert len(m["relationships"]) == 2


def test_sample_csv(tmp_path):
    p = tmp_path / "s.csv"
    assert sample_csv(p, rows=5) == 5


def test_sample_csv_uses_column_qualified_expressions(tmp_path):
    from aibi_toolkit.csvio import import_measures
    from aibi_toolkit.sample import sample_csv

    path = tmp_path / "sample.csv"
    sample_csv(path, rows=5)
    for row in import_measures(path):
        assert row["expression"] != "SUM()"
        assert row["expression"].startswith("SUM('")
        assert row["expression"] == f"SUM('{row['table']}'[Amount])"


def test_sample_model_honors_large_table_counts():
    m5 = sample_model(tables=5)
    assert [t["name"] for t in m5["tables"]] == [
        "Sales", "Customer", "Product", "Date", "Region",
    ]
    assert len(m5["relationships"]) == 4

    m12 = sample_model(tables=12)
    names = [t["name"] for t in m12["tables"]]
    assert len(names) == 12 and len(set(names)) == 12
    assert names[:4] == ["Sales", "Customer", "Product", "Date"]
    assert len(m12["relationships"]) == 11
    assert all(r["toTable"] != "Sales" for r in m12["relationships"])

    assert sample_model(tables=0)["tables"] == []
