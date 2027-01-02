"""Tests for the TMDL loader: a .pbip folder feeds into the same model dict."""

from __future__ import annotations

import json
from pathlib import Path

from aibi_toolkit.metadata import list_measures, list_tables, load_model, model_summary
from aibi_toolkit.tmdl import load_pbip

FIXTURE = Path(__file__).parent / "fixtures" / "pbip"


def test_load_pbip_reads_tables_measures_columns():
    model = load_pbip(FIXTURE)
    by_name = {t["name"]: t for t in model["tables"]}
    assert set(by_name) == {"Sales", "Customer", "Date"}

    sales = by_name["Sales"]
    measures = {m["name"]: m for m in sales["measures"]}
    assert measures["Total Sales"]["formatString"] == "$ #,##0.00"
    assert "SUMX" in measures["Total Sales"]["expression"]
    assert measures["No Format Measure"].get("formatString") is None
    assert len(sales["columns"]) == 4

    customer = by_name["Customer"]
    assert [m["name"] for m in customer["measures"]] == ["# Customers"]

    date = by_name["Date"]
    assert date["measures"] == []
    assert len(date["columns"]) == 1


def test_load_pbip_reads_relationships_into_shared_schema():
    model = load_pbip(FIXTURE)
    by_tab = {(r["fromTable"], r["toTable"]): r for r in model["relationships"]}
    assert by_tab[("Sales", "Date")]["fromColumn"] == "OrderDate"
    assert by_tab[("Sales", "Date")]["isActive"] is True
    assert by_tab[("Sales", "Customer")]["isActive"] is False


def test_summary_and_list_work_on_tmdl():
    model = load_model(str(FIXTURE))
    counts = model_summary(model)
    assert counts["tables"] == 3
    assert counts["measures"] == 4
    assert counts["columns"] == 7
    assert set(list_tables(model)) == {"Sales", "Customer", "Date"}
    names = {(m["table"], m["name"]) for m in list_measures(model)}
    assert ("Sales", "Total Sales") in names
    assert ("Customer", "# Customers") in names


def test_load_model_dispatches_directory_to_tmdl(tmp_path):
    # a directory is walked for a TMDL definition/, not read as JSON
    json_dir = tmp_path / "fixture.json"
    json_dir.write_text(json.dumps({"tables": [{"name": "JSONTable", "columns": [], "measures": []}]}))
    loaded_json = load_model(str(json_dir))
    assert loaded_json["tables"][0]["name"] == "JSONTable"

    loaded_tmdl = load_model(str(FIXTURE))
    assert {t["name"] for t in loaded_tmdl["tables"]} == {"Sales", "Customer", "Date"}


def test_load_model_directory_without_definition_is_a_clear_error(tmp_path):
    try:
        load_pbip(tmp_path)
    except ValueError as exc:
        assert "no TMDL tables" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_definition_folder_directly_is_accepted():
    direct = FIXTURE / "definition"
    model = load_pbip(direct)
    assert {t["name"] for t in model["tables"]} == {"Sales", "Customer", "Date"}


def test_summed_measure_expression_survives_roundtrip():
    measures = {m["name"]: m for m in load_pbip(FIXTURE)["tables"][2]["measures"]}
    assert measures["Total Sales"]["expression"] == "SUMX(\n\tSales,\n\tSales[Quantity]\n)"


def test_cli_path_loads_tmdl_folder():
    from aibi_toolkit.cli import main

    rc = main(["summary", str(FIXTURE)])
    assert rc == 0


def test_cli_audit_subcommand_on_tmdl_fixture():
    from aibi_toolkit.cli import main

    rc = main(["audit", str(FIXTURE)])
    assert rc in (0, 1)


def test_summary_and_tables_json_output(capsys, tmp_path):
    """`--json` on summary/tables emits stable machine-readable payloads."""
    from aibi_toolkit.cli import main

    model = tmp_path / "model.json"
    model.write_text(
        '{"tables": ['
        '{"name": "Customer", "columns": [{"name": "id"}], "measures": []},'
        '{"name": "Sales", "columns": [{"name": "id"}, {"name": "qty"}], "measures": [{"name": "m1"}]}'
        ']}',
        encoding="utf-8",
    )
    assert main(["summary", str(model), "--json"]) == 0
    import json as _json

    out = _json.loads(capsys.readouterr().out.strip())
    assert out == {"tables": 2, "measures": 1, "columns": 3, "relationships": 0}

    assert main(["tables", str(model), "--json"]) == 0
    assert _json.loads(capsys.readouterr().out.strip()) == ["Customer", "Sales"]


def test_measure_name_with_equals_sign_is_parsed_correctly():
    from aibi_toolkit.tmdl import _parse_measure_name

    assert _parse_measure_name("measure 'A = B' = [x] + 1") == ("A = B", "[x] + 1")
    assert _parse_measure_name("measure 'A''B' = SUM([x])") == ("A'B", "SUM([x])")
    assert _parse_measure_name("measure Calc = [x]") == ("Calc", "[x]")
    assert _parse_measure_name("measure 'Broken = [x]") is None


def test_unfenced_multiline_measure_keeps_its_expression(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tmeasure Total =\n"
        "\t\t\tVAR a = SUM(Sales[Amount])\n"
        "\t\t\t// keep me\n"
        "\t\t\tRETURN a\n"
        "\t\tformatString: 0\n"
        "\tmeasure Other = 1\n"
        "\tmeasure Empty =\n"
        "\t\tformatString: 0\n",
        encoding="utf-8",
    )
    by_name = {m["name"]: m for m in load_pbip(tmp_path)["tables"][0]["measures"]}
    assert by_name["Total"]["expression"] == "VAR a = SUM(Sales[Amount])\n// keep me\nRETURN a"
    assert by_name["Total"]["formatString"] == "0"
    assert by_name["Other"]["expression"] == "1"
    assert by_name["Empty"]["expression"] == ""


def test_fence_on_the_line_after_measure_equals_is_a_fenced_block(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tmeasure Total =\n"
        "\t\t```\n"
        "\t\tVAR a = SUM(Sales[Amount])\n"
        "\t\tRETURN a\n"
        "\t\t```\n"
        "\t\tformatString: 0\n"
        "\tmeasure Other = 1\n",
        encoding="utf-8",
    )
    by_name = {m["name"]: m for m in load_pbip(tmp_path)["tables"][0]["measures"]}
    assert by_name["Total"]["expression"] == "VAR a = SUM(Sales[Amount])\nRETURN a"
    assert by_name["Total"]["formatString"] == "0"
    assert by_name["Other"]["expression"] == "1"


def test_fenced_multiline_measure_keeps_blank_and_comment_lines(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tmeasure Total =\n"
        "\t\t```\n"
        "\t\tVAR a = SUM(Sales[Amount])\n"
        "\n"
        "\t\t// keep me\n"
        "\t\tRETURN a\n"
        "\t\t```\n"
        "\t\tformatString: 0\n"
        "\tmeasure Other = 1\n",
        encoding="utf-8",
    )
    by_name = {m["name"]: m for m in load_pbip(tmp_path)["tables"][0]["measures"]}
    assert by_name["Total"]["expression"] == "VAR a = SUM(Sales[Amount])\n\n// keep me\nRETURN a"
    assert by_name["Total"]["formatString"] == "0"
    assert by_name["Other"]["expression"] == "1"


def test_unfenced_continuation_less_indented_than_first_line_is_kept(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tmeasure Total =\n"
        "\t\t\tCALCULATE(\n"
        "\t\t\t\tSUM(Sales[Amount])\n"
        "\t\t)\n"
        "\t\tformatString: 0\n"
        "\t\tannotation Note = x\n",
        encoding="utf-8",
    )
    m = load_pbip(tmp_path)["tables"][0]["measures"][0]
    assert m["expression"].splitlines()[-1].strip() == ")"
    assert m["expression"].startswith("CALCULATE(") or "CALCULATE(" in m["expression"]
    assert m["formatString"] == "0"


def test_bare_flag_after_unfenced_expression_is_not_swallowed(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "S.tmdl").write_text(
        "table S\n"
        "\tmeasure A =\n"
        "\t\t\tSUM(S[x])\n"
        "\t\tisHidden\n"
        "\t\tformatString: 0\n",
        encoding="utf-8",
    )
    m = load_pbip(tmp_path)["tables"][0]["measures"][0]
    assert m["expression"] == "SUM(S[x])"
    assert m["isHidden"] is True
    assert m["formatString"] == "0"


def test_bare_ishidden_flag_is_exact_and_case_insensitive(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "S.tmdl").write_text(
        "table S\n"
        "\tcolumn A\n"
        "\t\tdataType: string\n"
        "\t\tIsHidden\n"
        "\tcolumn B\n"
        "\t\tdataType: string\n"
        "\t\tisHiddenFlag\n",
        encoding="utf-8",
    )
    columns = {c["name"]: c for c in load_pbip(tmp_path)["tables"][0]["columns"]}
    assert columns["A"]["isHidden"] is True
    assert "isHidden" not in columns["B"]


def test_colon_ishidden_property_parses_for_tables_columns_and_measures(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "S.tmdl").write_text(
        "table S\n"
        "\tisHidden: true\n"
        "\tcolumn A\n"
        "\t\tisHidden: true\n"
        "\tcolumn B\n"
        "\t\tisHidden: false\n"
        "\tmeasure M =\n"
        "\t\tSUM(S[A])\n"
        "\t\tisHidden: true\n"
        "\tmeasure N =\n"
        "\t\tSUM(S[B])\n"
        "\t\tisHidden: false\n",
        encoding="utf-8",
    )
    table = load_pbip(tmp_path)["tables"][0]
    assert table["isHidden"] is True
    columns = {c["name"]: c for c in table["columns"]}
    assert columns["A"]["isHidden"] is True
    assert columns["B"]["isHidden"] is False
    measures = {m["name"]: m for m in table["measures"]}
    assert measures["M"]["isHidden"] is True
    assert measures["N"]["isHidden"] is False


def test_closing_paren_at_property_indent_stays_in_expression(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "S.tmdl").write_text(
        "table S\n"
        "\tmeasure A =\n"
        "\t\t\tCALCULATE(\n"
        "\t\t\t\tSUM(S[x])\n"
        "\t\t)\n"
        "\t\tisHidden\n",
        encoding="utf-8",
    )
    m = load_pbip(tmp_path)["tables"][0]["measures"][0]
    assert [ln.strip() for ln in m["expression"].splitlines()] == ["CALCULATE(", "SUM(S[x])", ")"]
    assert m["isHidden"] is True


def test_calculated_column_name_excludes_its_expression(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tcolumn Calc = [a] + [b]\n"
        "\t\tdataType: int64\n"
        "\tcolumn 'Net = Gross' = [g]\n"
        "\tcolumn Plain\n"
        "\t\tdataType: string\n",
        encoding="utf-8",
    )
    cols = load_pbip(tmp_path)["tables"][0]["columns"]
    assert [c["name"] for c in cols] == ["Calc", "Net = Gross", "Plain"]
    assert cols[0]["dataType"] == "int64"


def test_calculated_columns_keep_expression_and_type(tmp_path):
    from aibi_toolkit.metadata import calculated_columns

    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tcolumn Calc = 1+1\n"
        "\t\ttype: calculated\n"
        "\t\texpression: 1+1\n"
        "\tcolumn Inline = [a] + [b]\n"
        "\tcolumn Property\n"
        "\t\ttype: calculated\n"
        "\t\texpression: 2*2\n"
        "\tcolumn Plain\n"
        "\t\tdataType: string\n",
        encoding="utf-8",
    )
    model = load_pbip(tmp_path)
    cols = model["tables"][0]["columns"]
    assert cols == [
        {"name": "Calc", "type": "calculated", "expression": "1+1"},
        {"name": "Inline", "type": "calculated", "expression": "[a] + [b]"},
        {"name": "Property", "type": "calculated", "expression": "2*2"},
        {"name": "Plain", "dataType": "string"},
    ]
    assert [(c["name"], c["expression"]) for c in calculated_columns(model)] == [
        ("Calc", "1+1"),
        ("Inline", "[a] + [b]"),
        ("Property", "2*2"),
    ]


def test_calculated_columns_parse_multiline_and_fenced_expressions(tmp_path):
    from aibi_toolkit.metadata import calculated_columns

    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Sales.tmdl").write_text(
        "table Sales\n"
        "\tcolumn Unfenced =\n"
        "\t\t\t[a] + [b]\n"
        "\t\tformatString: 0.0\n"
        "\tcolumn Fenced = ```\n"
        "\t\t\t[a] * 2\n"
        "\t\t\t```\n"
        "\tcolumn Inline = [a] - [b]\n",
        encoding="utf-8",
    )
    model = load_pbip(tmp_path)
    cols = model["tables"][0]["columns"]
    assert [(c["name"], c.get("expression")) for c in cols] == [
        ("Unfenced", "[a] + [b]"),
        ("Fenced", "[a] * 2"),
        ("Inline", "[a] - [b]"),
    ]
    assert cols[0]["formatString"] == "0.0"
    assert [(c["name"], c["expression"]) for c in calculated_columns(model)] == [
        ("Unfenced", "[a] + [b]"),
        ("Fenced", "[a] * 2"),
        ("Inline", "[a] - [b]"),
    ]


def test_tmdl_files_with_a_utf8_bom_load(tmp_path):
    definition = tmp_path / "definition"
    (definition / "tables").mkdir(parents=True)
    (definition / "tables" / "Sales.tmdl").write_bytes(
        b"\xef\xbb\xbftable Sales\n\tmeasure Total = SUM(Sales[Amount])\n"
    )
    (definition / "relationships.tmdl").write_bytes(
        b"\xef\xbb\xbfrelationship r1\n\tfromColumn: Sales.Key\n\ttoColumn: Date.Key\n"
    )
    model = load_pbip(tmp_path)
    assert [t["name"] for t in model["tables"]] == ["Sales"]
    assert model["tables"][0]["measures"][0]["name"] == "Total"
    assert model["relationships"][0]["fromTable"] == "Sales"


def test_relationship_columns_with_dotted_or_quoted_table_names(tmp_path):
    definition = tmp_path / "definition"
    (definition / "tables").mkdir(parents=True)
    (definition / "tables" / "Sales.tmdl").write_text("table Sales\n", encoding="utf-8")
    (definition / "relationships.tmdl").write_text(
        "relationship r1\n"
        "\tfromColumn: Sales.'Date.Key'\n"
        "\ttoColumn: 'Dim.Date'.Key\n"
        "relationship r2\n"
        "\tfromColumn: 'O''Brien'.'Order Id'\n"
        "\ttoColumn: Orders.Id\n",
        encoding="utf-8",
    )
    first, second = load_pbip(tmp_path)["relationships"]
    assert (first["fromTable"], first["fromColumn"]) == ("Sales", "Date.Key")
    assert (first["toTable"], first["toColumn"]) == ("Dim.Date", "Key")
    assert (second["fromTable"], second["fromColumn"]) == ("O'Brien", "Order Id")
    assert (second["toTable"], second["toColumn"]) == ("Orders", "Id")


def test_calculation_group_block_does_not_leak_properties(tmp_path):
    tables = tmp_path / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Calc.tmdl").write_text(
        "table Calc\n"
        "\tcolumn Name\n"
        "\t\tdataType: string\n"
        "\tcalculationGroup\n"
        "\t\tformatString: 0\n",
        encoding="utf-8",
    )
    column = load_pbip(tmp_path)["tables"][0]["columns"][0]
    assert column == {"name": "Name", "dataType": "string"}
