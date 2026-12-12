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
