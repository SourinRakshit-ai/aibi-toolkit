from __future__ import annotations

"""DAX filter-context snippets."""

from .dax import bracket, column_ref, quote_table


def build_topn_measure(measure: str, table: str, column: str, top: int = 10, name: str = "Top N") -> str:
    """Show a measure filtered to the top N items of a column."""
    return (
        f"{name} {measure} =\n"
        f"VAR _top = TOPN({top}, ALLSELECTED({quote_table(table)}{bracket(column)}), {bracket(measure)})\n"
        f"RETURN CALCULATE({bracket(measure)}, KEEPFILTERS(_top))"
    )


def build_contains_filter(table: str, column: str, values: list[str], name: str = "Filtered") -> str:
    """Snippet filtering a table by a list of values."""
    joined = ", ".join(f'"{v.replace(chr(34), chr(34) * 2)}"' for v in values)
    return f"{name} =\nCALCULATE([Selected Measure], FILTER({quote_table(table)}, {quote_table(table)}{bracket(column)} IN {{{joined}}}))"


def build_isfiltered_check(
    column: str = "Table.Column", name: str = "Has Filter"
) -> str:
    """Guard measure reporting whether a column has cross-filtering."""
    return f"{name} =\nIF(ISFILTERED({column_ref(column)}), 1, 0)"


def build_remove_all(table: str, name: str = "Unfiltered") -> str:
    """Measure with all filters removed from a table."""
    return f"{name} =\nCALCULATE([Selected Measure], REMOVEFILTERS({quote_table(table)}))"
