from aibi_toolkit.dax import build_safe_ratio, build_sum_measure


def test_sum_measure():
    dax = build_sum_measure("Sales", "Amount", "Total Sales")
    assert dax.startswith("Total Sales =")
    assert "SUM" in dax


def test_safe_ratio():
    dax = build_safe_ratio("Sales", "Units", "ASP")
    assert "DIVIDE" in dax


def test_cumulative():
    from aibi_toolkit.dax import build_cumulative_measure
    dax = build_cumulative_measure("Total", "'Calendar'[Date]", "Cum Total")
    assert "MAX" in dax and "CALCULATE" in dax


def test_quarter():
    from aibi_toolkit.dax import build_quarter_measure
    assert "TOTALQTD" in build_quarter_measure("Total", "'Calendar'[Date]", "QTD")


def test_previous():
    from aibi_toolkit.dax import build_previous_period
    assert "DATEADD" in build_previous_period("Total", "'Calendar'[Date]", "Prev")


def test_date_builders_render_column_references():
    from aibi_toolkit.dax import (
        build_cumulative_measure,
        build_mom_measure,
        build_previous_period,
        build_pyo_measure,
        build_quarter_measure,
        build_ytd_measure,
    )

    assert "TOTALYTD([Sales], 'Dates'[Date])" in build_ytd_measure(
        "Sales", "Dates.Date", "Sales YTD"
    )
    assert "PREVIOUSMONTH('Dates'[Date])" in build_mom_measure(
        "Sales", "Sales MoM", "Dates.Date"
    )
    assert "SAMEPERIODLASTYEAR('Dates'[Date])" in build_pyo_measure(
        "Sales", "Dates.Date", "Sales PY"
    )
    assert "MAX('Dates'[Date])" in build_cumulative_measure(
        "Sales", "Dates.Date", "Running"
    )
    assert "TOTALQTD([Sales], 'Dates'[Date])" in build_quarter_measure(
        "Sales", "Dates.Date", "Sales QTD"
    )
    assert "DATEADD('Dates'[Date], -1, MONTH)" in build_previous_period(
        "Sales", "Dates.Date", "Prev"
    )


def test_column_ref_preserves_existing_dax_references():
    from aibi_toolkit.dax import column_ref

    assert column_ref("'Calendar'[Date]") == "'Calendar'[Date]"
    assert column_ref("[Date]") == "[Date]"
    assert column_ref("Dates.Date") == "'Dates'[Date]"


def test_build_rank_measure_renders_qualified_columns():
    from aibi_toolkit.dax import build_rank_measure

    qualified = build_rank_measure("Sales.Amount", "Rank")
    assert "RANKX(ALLSELECTED(), 'Sales'[Amount], , DESC, DENSE)" in qualified
    assert "[Amount]" in build_rank_measure("[Amount]", "Rank")
    assert "'Calendar'[Date]" in build_rank_measure("'Calendar'[Date]", "Rank")


def test_safe_ratio_falls_back_for_an_empty_alternate():
    from aibi_toolkit.dax import build_safe_ratio

    assert "DIVIDE([Revenue], [Cost], 0)" in build_safe_ratio(
        "Revenue", "Cost", "Margin", alt="   "
    )
    assert "DIVIDE([Revenue], [Cost], BLANK())" in build_safe_ratio(
        "Revenue", "Cost", "Margin", alt="BLANK()"
    )


def test_builders_escape_quotes_in_tables_and_brackets_in_columns():
    from aibi_toolkit.dax import (
        build_cumulative_measure,
        build_distinctcount_measure,
        build_sum_measure,
        build_ytd_measure,
        column_ref,
    )
    from aibi_toolkit.filters import (
        build_contains_filter,
        build_remove_all,
        build_topn_measure,
    )

    assert "VAR _rows = 'O''Brien'" in build_sum_measure("O'Brien", "Amt", "T")
    assert "_rows[A]]B]" in build_sum_measure("T", "A]B", "T")
    assert "DISTINCTCOUNT('O''Brien'[A]]B])" in build_distinctcount_measure("O'Brien", "A]B", "D")
    assert column_ref("O'Brien.Key]") == "'O''Brien'[Key]]]"
    assert column_ref("A]B") == "[A]]B]"
    assert "TOTALYTD([M]]x], [A]]B])" in build_ytd_measure("M]x", "A]B", "Y")
    assert "ALLSELECTED('O''Brien'[A]]B])" in build_topn_measure("M", "O'Brien", "A]B")
    assert "REMOVEFILTERS('O''Brien')" in build_remove_all("O'Brien")
    assert "FILTER('O''Brien', 'O''Brien'[A]]B] IN" in build_contains_filter("O'Brien", "A]B", ["x"])
    assert build_cumulative_measure("T", "'Calendar'[Date]", "C").count("'Calendar'[Date]") == 3
