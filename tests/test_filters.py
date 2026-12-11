from aibi_toolkit.filters import build_isfiltered_check, build_topn_measure


def test_topn():
    dax = build_topn_measure("Total", "Sales", "Product", 5)
    assert "TOPN(5" in dax
    assert "KEEPFILTERS" in dax


def test_isfiltered():
    assert "ISFILTERED" in build_isfiltered_check()


def test_topn_uses_the_requested_column():
    dax = build_topn_measure("Total Sales", "Sales", "CustomerKey", 5, "Top 5")
    assert "ALLSELECTED('Sales'[CustomerKey])" in dax


def test_isfiltered_check_names_a_column():
    dax = build_isfiltered_check("Sales.Region", "Region Filtered")
    assert "IF(ISFILTERED('Sales'[Region]), 1, 0)" in dax


def test_contains_filter_escapes_quotes_in_values():
    from aibi_toolkit.filters import build_contains_filter

    dax = build_contains_filter("Sales", "Region", ['O"Brien', "East"])
    assert 'IN {"O""Brien", "East"}' in dax
