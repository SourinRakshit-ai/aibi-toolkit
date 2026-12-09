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
