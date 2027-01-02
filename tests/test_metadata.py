from aibi_toolkit.metadata import list_measures, model_summary

MODEL = {
    "tables": [
        {"name": "Sales", "measures": [{"name": "Total"}], "columns": [{"name": "A"}, {"name": "B"}]},
        {"name": "Dim", "measures": [], "columns": [{"name": "C"}]},
    ]
}


def test_list_measures():
    assert list_measures(MODEL)[0]["table"] == "Sales"


def test_summary():
    s = model_summary(MODEL)
    assert s == {"tables": 2, "measures": 1, "columns": 3, "relationships": 0}
    with_rel = {**MODEL, "relationships": [{"fromTable": "Sales", "toTable": "Dim"}]}
    assert model_summary(with_rel)["relationships"] == 1


def test_find_unused_measures():
    from aibi_toolkit.metadata import find_unused_measures
    model = {"tables": [{"name": "S", "measures": [{"name": "A"}, {"name": "B", "formatString": "#,0"}]}]}
    assert find_unused_measures(model) == ["A"]


def test_count_standalone():
    from aibi_toolkit.metadata import count_standalone_measures
    model = {"tables": [{"name": "M", "measures": [{"name": "x"}], "columns": []}, {"name": "S", "measures": [], "columns": [{"name": "c"}]}]}
    assert count_standalone_measures(model) == 1


def test_relationships():
    from aibi_toolkit.metadata import relationships
    model = {"relationships": [{"fromTable": "Sales", "toTable": "Dim", "isActive": True}]}
    assert relationships(model)[0]["from"] == "Sales"


def test_hidden_objects():
    from aibi_toolkit.metadata import hidden_objects
    model = {"tables": [{"name": "H", "isHidden": True, "columns": [{"name": "c", "isHidden": True}]}]}
    assert hidden_objects(model) == ["table:H", "column:c"]


def test_calculated_columns():
    from aibi_toolkit.metadata import calculated_columns
    model = {"tables": [{"name": "T", "columns": [{"name": "c", "type": "calculated", "expression": "1+1"}]}]}
    assert calculated_columns(model)[0]["expression"] == "1+1"


def test_list_measures_table_filter_is_case_insensitive():
    from aibi_toolkit.metadata import list_measures

    model = {"tables": [{"name": "Sales", "measures": [{"name": "Total"}]}]}
    assert len(list_measures(model, "Sales")) == 1
    assert len(list_measures(model, "sales")) == 1
    assert len(list_measures(model, "SALES")) == 1
    assert list_measures(model, "Customer") == []


def test_measures_missing_format_and_deprecated_alias():
    from aibi_toolkit.metadata import find_unused_measures, measures_missing_format

    model = {
        "tables": [{"name": "Sales", "measures": [
            {"name": "Formatted", "formatString": "#,0"},
            {"name": "Raw"},
        ]}]
    }
    assert measures_missing_format(model) == ["Raw"]
    assert find_unused_measures(model) == measures_missing_format(model)


def test_hidden_objects_includes_hidden_measures():
    from aibi_toolkit.metadata import hidden_objects

    model = {"tables": [{"name": "Sales", "columns": [{"name": "C", "isHidden": True}],
                         "measures": [{"name": "Secret", "isHidden": True},
                                      {"name": "Visible"}]}]}
    assert hidden_objects(model) == ["column:C", "measure:Secret"]


def test_hidden_objects_ignores_false_like_string_flags():
    from aibi_toolkit.metadata import hidden_objects

    model = {"tables": [{
        "name": "T", "isHidden": "false",
        "columns": [
            {"name": "C1", "isHidden": "0"},
            {"name": "C2", "isHidden": " no "},
            {"name": "C3", "isHidden": ""},
            {"name": "C4", "isHidden": "TRUE"},
        ],
        "measures": [
            {"name": "M1", "isHidden": "False"},
            {"name": "M2", "isHidden": True},
        ],
    }]}
    assert hidden_objects(model) == ["column:C4", "measure:M2"]


def test_list_tables_tolerates_a_nameless_table():
    from aibi_toolkit.metadata import list_tables

    model = {"tables": [{"name": "Sales"}, {"measures": []}]}
    assert list_tables(model) == ["Sales", "?"]


_BAD_SHAPES = {
    "tables must be a list": {"tables": {"a": 1}},
    "tables[0] must be an object": {"tables": ["T"]},
    "tables[0].measures must be a list": {"tables": [{"name": "T", "measures": None}]},
    "tables[0].measures[0] must be an object": {"tables": [{"name": "T", "measures": ["x"]}]},
    "tables[1].columns[0] must be an object": {
        "tables": [{"name": "A"}, {"name": "B", "columns": [3]}]
    },
    "relationships[0] must be an object": {"tables": [], "relationships": ["x"]},
}


def test_load_model_rejects_malformed_nested_shapes(tmp_path):
    import json

    import pytest

    from aibi_toolkit.metadata import load_model

    for expected, obj in _BAD_SHAPES.items():
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(obj), encoding="utf-8")
        with pytest.raises(TypeError, match=expected.replace("[", r"\[").replace("]", r"\]")):
            load_model(str(path))


def test_load_model_accepts_partial_models(tmp_path):
    import json

    from aibi_toolkit.metadata import load_model

    for obj in ({}, {"tables": []}, {"tables": [{"name": "T"}]}, {"relationships": []}):
        path = tmp_path / "ok.json"
        path.write_text(json.dumps(obj), encoding="utf-8")
        assert load_model(str(path)) == obj


_NAMELESS = {
    "tables": [
        {"columns": [{"type": "calculated", "expression": "1", "isHidden": True}],
         "measures": [{"expression": "SUM(x)", "isHidden": True}, {"expression": "[a] / [b]"}],
         "isHidden": True},
        {"name": "Named", "columns": [{"name": "c"}], "measures": [{"name": "M"}]},
    ],
    "relationships": [{"fromTable": "Named", "toTable": "Named"}],
}


def test_nameless_entries_degrade_to_a_placeholder_everywhere():
    from aibi_toolkit.audit import audit_measures, audit_score, audit_tables
    from aibi_toolkit.diagram import mermaid_tables
    from aibi_toolkit.integrity import orphan_tables
    from aibi_toolkit.lint import lint_model
    from aibi_toolkit.metadata import (
        calculated_columns,
        hidden_objects,
        list_measures,
        measures_missing_format,
        name_of,
    )
    from aibi_toolkit.profile import heavy_meaning_change, profile_model

    assert name_of({}) == "?" and name_of({"name": "X"}) == "X"
    assert audit_measures(_NAMELESS)["missing_format"] == ["?", "?", "M"]
    assert audit_measures(_NAMELESS)["duplicate_names"] == ["?"]
    assert 0 <= audit_score(_NAMELESS) <= 100
    assert audit_tables(_NAMELESS)["empty"] == []
    assert hidden_objects(_NAMELESS) == ["table:?", "column:?", "measure:?"]
    assert calculated_columns(_NAMELESS)[0]["table"] == "?"
    assert measures_missing_format(_NAMELESS) == ["?", "?", "M"]
    assert [m["table"] for m in list_measures(_NAMELESS)][:2] == ["?", "?"]
    assert orphan_tables(_NAMELESS) == ["?"]
    assert "T0[_]" in mermaid_tables(_NAMELESS)
    assert list(lint_model(_NAMELESS)) == ["?.?"]
    assert profile_model(_NAMELESS)["count"] == 3
    assert heavy_meaning_change(_NAMELESS)["worst"] >= 1


def test_autofix_and_format_report_tolerate_nameless_measures(tmp_path):
    from aibi_toolkit.autofix import autofix_model
    from aibi_toolkit.measure import format_report

    model = {"tables": [{"name": "T", "measures": [{"expression": "SUM(x)"}]}]}
    result = autofix_model(model)
    assert "name" not in model["tables"][0]["measures"][0]
    assert result["changes"] == ["format for '?' -> $#,0.00"]
    out = tmp_path / "formats.csv"
    format_report(model, out)
    assert 'T,?,"#,0.00"' in out.read_text(encoding="utf-8")


def test_load_model_reads_json_with_a_utf8_bom(tmp_path):
    from aibi_toolkit.metadata import load_model

    path = tmp_path / "model.json"
    path.write_bytes(b"\xef\xbb\xbf" + b'{"tables": [{"name": "Sales"}]}')
    assert load_model(str(path))["tables"][0]["name"] == "Sales"


def test_relationships_normalizes_is_active_spellings():
    from aibi_toolkit.metadata import relationships

    model = {"relationships": [
        {"fromTable": "A", "toTable": "B", "isActive": "false"},
        {"fromTable": "A", "toTable": "B", "isActive": "0"},
        {"fromTable": "A", "toTable": "B", "isActive": " no "},
        {"fromTable": "A", "toTable": "B", "isActive": ""},
        {"fromTable": "A", "toTable": "B", "isActive": "TRUE"},
        {"fromTable": "A", "toTable": "B", "isActive": 1},
        {"fromTable": "A", "toTable": "B", "isActive": True},
        {"fromTable": "A", "toTable": "B"},
    ]}
    assert [r["active"] for r in relationships(model)] == [
        False, False, False, False, True, True, True, True
    ]
