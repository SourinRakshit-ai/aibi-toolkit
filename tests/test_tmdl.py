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
