from aibi_toolkit.csvio import export_measures, import_measures


def test_roundtrip(tmp_path):
    rows = [{"table": "Sales", "name": "Total", "expression": "SUM()", "formatString": "#,0"}]
    p = tmp_path / "m.csv"
    export_measures(rows, p)
    assert import_measures(p) == rows


def test_diff(tmp_path):
    from aibi_toolkit.csvio import diff_inventories
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    export_measures([{"table": "S", "name": "T1", "expression": "1", "formatString": ""}], a)
    export_measures([{"table": "S", "name": "T2", "expression": "1", "formatString": ""}], b)
    d = diff_inventories(a, b)
    assert d["added"] == [("S", "T2")]
    assert d["removed"] == [("S", "T1")]


def test_import_measures_reads_files_with_and_without_a_bom(tmp_path):
    from aibi_toolkit.csvio import import_measures

    body = "table,name,expression\r\nSales,Total,SUM(x)\r\n"
    plain = tmp_path / "plain.csv"
    plain.write_text(body, encoding="utf-8", newline="")
    with_bom = tmp_path / "bom.csv"
    with_bom.write_text(body, encoding="utf-8-sig", newline="")
    expected = [{"table": "Sales", "name": "Total", "expression": "SUM(x)"}]
    assert import_measures(plain) == expected
    assert import_measures(with_bom) == expected


def test_import_measures_rejects_missing_required_header_columns(tmp_path):
    import pytest

    from aibi_toolkit.csvio import import_measures

    path = tmp_path / "bad_header.csv"
    path.write_text("table,name\n", encoding="utf-8")
    with pytest.raises(
        ValueError, match=r"CSV header missing required fields: \['expression'\]"
    ):
        import_measures(path)
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(
        ValueError,
        match=r"CSV header missing required fields: \['table', 'name', 'expression'\]",
    ):
        import_measures(empty)


def test_import_measures_rejects_whitespace_only_required_fields(tmp_path):
    import pytest

    from aibi_toolkit.csvio import import_measures

    path = tmp_path / "blank.csv"
    path.write_text(
        "table,name,expression\n"
        "   ,Total,SUM(x)\n"
        "Sales, \t ,SUM(x)\n"
        "Sales,Total,   \n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"Row 2 missing required fields: \['table'\]"):
        import_measures(path)
    path.write_text("table,name,expression\nSales,Total,   \n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"Row 2 missing required fields: \['expression'\]"):
        import_measures(path)
    path.write_text("table,name,expression\n Sales , Total , SUM(x) \n", encoding="utf-8")
    assert import_measures(path) == [
        {"table": " Sales ", "name": " Total ", "expression": " SUM(x) "}
    ]
