from aibi_toolkit.autofix import autofix_model, fix_measure_name, suggest_format


def test_fix_measure_name():
    assert fix_measure_name("total sales amount ") == "Total Sales Amount"


def test_suggest_format():
    assert suggest_format("ASP = DIVIDE([Sales], [Units], 0)") == "#,0"


def test_autofix_model():
    model = {"tables": [{"name": "S", "measures": [{"name": "total_2", "expression": "SUM()"}]}]}
    r = autofix_model(model)
    assert r["count"] >= 1
    assert model["tables"][0]["measures"][0]["formatString"] == "$#,0.00"


def test_truncate_rejects_negative_limits():
    import pytest

    from aibi_toolkit.autofix import truncate

    with pytest.raises(ValueError, match="limit must be non-negative"):
        truncate("abcdef", -1)
    assert truncate("abcdef", 3) == "abc"


def test_suggest_format_matches_whole_count_functions():
    from aibi_toolkit.autofix import suggest_format

    assert suggest_format("COUNTROWS(T)") == "#,0"
    assert suggest_format("COUNT([x])") == "#,0"
    assert suggest_format("DISTINCTCOUNT([x])") == "#,0"
    assert suggest_format("DISCOUNT([x])") == "$#,0.00"
    assert suggest_format("SUM([Discount])") == "$#,0.00"
    assert suggest_format("SUM([Rate %])") == "0.0%"


def test_suggest_format_detects_percent_beyond_forty_characters():
    from aibi_toolkit.autofix import suggest_format

    expression = "SUM([Long Column Name Here That Pushes Percent Marker Beyond Forty Characters %])"
    assert len(expression) > 40
    assert suggest_format(expression) == "0.0%"


def test_suggest_format_ignores_string_literals_and_comments():
    from aibi_toolkit.autofix import suggest_format

    assert suggest_format('"50% target" & SUM(Sales)') == "$#,0.00"
    assert suggest_format("SUM(Sales) // 50%") == "$#,0.00"
    assert suggest_format("/* 50% */ SUM(Sales)") == "$#,0.00"
    assert suggest_format("SUM(Sales) -- 50%") == "$#,0.00"
    assert suggest_format('"DIVIDE(x)" & SUM(Sales)') == "$#,0.00"
    assert suggest_format("SUM([Rate %])") == "0.0%"


def test_autofix_never_renames_measures_into_duplicates():
    model = {"tables": [{"name": "T", "measures": [
        {"name": "Total 2", "formatString": "#,0"},
        {"name": "Total 3", "formatString": "#,0"},
        {"name": "Other 2", "formatString": "#,0"},
    ]}]}
    result = autofix_model(model)
    names = [m["name"] for m in model["tables"][0]["measures"]]
    assert names == ["Total", "Total 3", "Other"]
    assert len({n.lower() for n in names}) == len(names)
    assert result["skipped"] == ["measure 'Total 3' kept: 'Total' is already used in this table"]
    assert result["count"] == 2


def test_autofix_collision_check_is_per_table_and_idempotent():
    model = {"tables": [
        {"name": "A", "measures": [{"name": "Total 2", "formatString": "#,0"}]},
        {"name": "B", "measures": [{"name": "Total 3", "formatString": "#,0"}]},
    ]}
    first = autofix_model(model)
    assert [t["measures"][0]["name"] for t in model["tables"]] == ["Total", "Total"]
    assert first["skipped"] == []
    assert autofix_model(model)["count"] == 0


def test_autofix_never_renames_a_measure_to_an_empty_name():
    from aibi_toolkit.autofix import autofix_model

    model = {"tables": [{"name": "T", "measures": [
        {"name": "___", "expression": "1", "formatString": "0"},
    ]}]}
    result = autofix_model(model)
    assert model["tables"][0]["measures"][0]["name"] == "___"
    assert any("empty" in note for note in result["skipped"])


def test_autofix_tolerates_a_null_expression():
    from aibi_toolkit.autofix import autofix_model

    model = {"tables": [{"name": "T", "measures": [
        {"name": "A", "expression": None},
        {"name": "B"},
    ]}]}
    result = autofix_model(model)
    assert result["count"] == 2
    assert all(m["formatString"] for m in model["tables"][0]["measures"])


def test_autofix_rewrites_references_to_renamed_measures():
    from aibi_toolkit.autofix import autofix_model

    model = {"tables": [
        {"name": "Sales", "columns": [{"name": "total_cost"}], "measures": [
            {"name": "total_sales", "expression": "SUM(Sales[amt])", "formatString": "0"},
            {"name": "Margin", "formatString": "0", "expression": (
                '[total_sales] - Sales[total_sales] - \'Sales\'[total_sales]'
                ' + "[total_sales]" // [total_sales]\n + [total_cost]'
            )},
            {"name": "total_cost2", "expression": "[total_sales] / 2", "formatString": "0"},
        ]},
    ]}
    result = autofix_model(model)
    margin = model["tables"][0]["measures"][1]["expression"]
    assert margin == (
        '[Total Sales] - Sales[Total Sales] - \'Sales\'[Total Sales]'
        ' + "[total_sales]" // [total_sales]\n + [total_cost]'
    )
    assert model["tables"][0]["measures"][2]["expression"] == "[Total Sales] / 2"
    assert any("Margin" in c for c in result["changes"])
