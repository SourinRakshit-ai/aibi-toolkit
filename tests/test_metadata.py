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
    assert s == {"tables": 2, "measures": 1, "columns": 3}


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
