from __future__ import annotations

"""DAX snippet builders."""


def column_ref(value: str) -> str:
    """Render `Table.Column` (or a bare column) as a DAX column reference.

    A value that is already a DAX reference (`'Calendar'[Date]`,
    `[Date]`) passes through unchanged so callers can keep using the
    literal syntax they wrote.
    """
    if "[" in value or value.startswith("'"):
        return value
    table, dot, column = value.partition(".")
    if dot and table and column:
        return f"'{table}'[{column}]"
    return f"[{value}]"


def build_sum_measure(table: str, column: str, name: str) -> str:
    """SUM measure using the safe, readable pattern."""
    return (
        f"{name} =\n"
        f"VAR _rows = '{table}'\n"
        f"RETURN SUM(_rows[{column}])"
    )


def build_distinctcount_measure(table: str, column: str, name: str) -> str:
    """DISTINCTCOUNT measure snippet."""
    return f"{name} =\nDISTINCTCOUNT('{table}'[{column}])"


def build_safe_ratio(numerator: str, denominator: str, name: str, alt: str = "0") -> str:
    """Ratio wrapped in DIVIDE so divide-by-zero never errors."""
    fallback = alt if alt.strip() else "0"
    return f"{name} =\nDIVIDE([{numerator}], [{denominator}], {fallback})"


def build_ytd_measure(base: str, date_column: str, name: str) -> str:
    """Year-to-date measure over a base measure and a date column."""
    return f"{name} =\nTOTALYTD([{base}], {column_ref(date_column)})"


def build_mom_measure(
    base: str, name: str, date_column: str = "Date.Date"
) -> str:
    """Month-over-month measure over a base measure and a date column."""
    return (
        f"{name} =\n"
        f"VAR _prev = CALCULATE([{base}], PREVIOUSMONTH({column_ref(date_column)}))\n"
        f"RETURN DIVIDE([{base}] - _prev, _prev)"
    )


def build_rank_measure(column: str, name: str) -> str:
    """Rank measure snippet."""
    return (
        f"{name} =\n"
        f"RANKX(ALLSELECTED(), [{column}], , DESC, DENSE)"
    )


def build_soy_measure(base: str, date_column: str, name: str) -> str:
    """Start-of-year-to-date variant alias for TOTALYTD."""
    return build_ytd_measure(base, date_column, name)


def build_pyo_measure(base: str, date_column: str, name: str) -> str:
    """Prior-year-over-year measure."""
    return (
        f"{name} =\n"
        f"VAR _prev = CALCULATE([{base}], SAMEPERIODLASTYEAR({column_ref(date_column)}))\n"
        f"RETURN DIVIDE([{base}] - _prev, _prev)"
    )


def build_cumulative_measure(base: str, date_column: str, name: str) -> str:
    """Running-total measure."""
    return (
        f"{name} =\n"
        f"VAR _max = MAX({column_ref(date_column)})\n"
        f"RETURN CALCULATE([{base}], FILTER(ALL({column_ref(date_column)}), {column_ref(date_column)} <= _max))"
    )


def build_sliceresponsive_measure(base: str, name: str = "Default") -> str:
    """Baseline measure that ignores slicers for comparison views."""
    return f"{name} =\nCALCULATE([{base}], ALLSELECTED())"


def build_quarter_measure(base: str, date_column: str, name: str) -> str:
    """Quarter-to-date measure."""
    return (
        f"{name} =\n"
        f"TOTALQTD([{base}], {column_ref(date_column)})"
    )


def build_previous_period(base: str, shift: str, name: str) -> str:
    """Shifted-period measure (e.g. previous month)."""
    return f"{name} =\nCALCULATE([{base}], DATEADD({column_ref(shift)}, -1, MONTH))"
