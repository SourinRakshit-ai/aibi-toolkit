from aibi_toolkit.measure import currency_format, detect_format, percent_format


def test_currency_usd():
    assert currency_format("USD") == "$#,0.00"


def test_currency_inr():
    assert currency_format("INR", 0) == "₹#,0"


def test_percent():
    assert percent_format(1) == "0.0%"


def test_detect_float():
    assert detect_format(12.5) == "#,0.00"


def test_smart_format_currency():
    from aibi_toolkit.measure import smart_format
    assert smart_format(5000) == "$#,0.00"


def test_resolve_format():
    from aibi_toolkit.measure import resolve_format
    assert resolve_format("pct") == "0.0%"


def test_human_readable():
    from aibi_toolkit.measure import human_readable
    assert human_readable(1_240_000) == "1.2M"
    assert human_readable(340) == "340"


def test_format_key():
    from aibi_toolkit.measure import format_key_from_format
    assert format_key_from_format("0.0%") == "percent"
    assert format_key_from_format("$#,0.00") == "currency"
    assert format_key_from_format("#,0") == "number"


def test_validate_format():
    from aibi_toolkit.measure import validate_format
    assert validate_format("%$") == ["mixes percent and currency tokens"]
    assert validate_format("#,0") == []


def test_validate_format_percent_formats_pass():
    from aibi_toolkit.measure import validate_format
    assert validate_format("0.00%") == []
    assert validate_format("0.0%") == []


def test_validate_format_unbalanced_braces():
    from aibi_toolkit.measure import validate_format
    assert validate_format("{") == ["unbalanced braces"]
    assert validate_format("a}b") == ["unbalanced braces"]


def test_scale():
    from aibi_toolkit.measure import scale_number
    assert scale_number(1.005) == 1.0


def test_percent_format_zero_decimals():
    from aibi_toolkit.measure import percent_format

    assert percent_format(0) == "0%"
    assert percent_format(1) == "0.0%"


def test_detect_format_percent_threshold():
    from aibi_toolkit.measure import detect_format

    assert detect_format(0.5) == "0.0%"
    assert detect_format(5.2) == "#,0.00"
    assert detect_format(12.5) == "#,0.00"


def test_smart_format_negative_and_small():
    from aibi_toolkit.measure import smart_format

    assert smart_format(-5) == "#,0.00"
    assert smart_format(5) == "#,0.00"
    assert smart_format(0.5) == "0.00%"
    assert smart_format(-0.5) == "0.00%"
    assert smart_format(5000) == "$#,0.00"


def test_human_readable_boundary_carry():
    from aibi_toolkit.measure import human_readable

    assert human_readable(999_999) == "1.0M"
    assert human_readable(999_999_999) == "1.0B"
    assert human_readable(1_240_000) == "1.2M"


def test_human_readable_beyond_billions():
    from aibi_toolkit.measure import human_readable

    assert human_readable(1e12) == "1.0T"
    assert human_readable(1e15) == "1.0Qa"
    assert human_readable(1.5e12) == "1.5T"
    assert human_readable(999_999) == "1.0M"
    assert human_readable(999) == "999"


def test_human_readable_non_finite():
    from aibi_toolkit.measure import human_readable

    assert human_readable(float("inf")) == "inf"
    assert human_readable(float("-inf")) == "-inf"
    assert human_readable(float("nan")) == "nan"


def test_human_readable_negative_zero_renders_zero():
    from aibi_toolkit.measure import human_readable

    assert human_readable(-0.0) == "0"
    assert human_readable(0.0) == "0"
    assert human_readable(-1) == "-1"


def test_human_readable_keeps_fractional_values_below_one():
    from aibi_toolkit.measure import human_readable

    assert human_readable(0.5) == "0.5"
    assert human_readable(0.25) == "0.25"
    assert human_readable(0.001) == "0.001"
    assert human_readable(0.999) == "0.999"
    assert human_readable(-0.5) == "-0.5"
    assert human_readable(1.5) == "1.5"
    assert human_readable(999) == "999"
    assert human_readable(-1) == "-1"


def test_smart_format_uses_the_magnitude_of_negative_values():
    from aibi_toolkit.measure import smart_format

    assert smart_format(-5000) == smart_format(5000) == "$#,0.00"
    assert smart_format(-1e6, "EUR") == smart_format(1e6, "EUR")
    assert smart_format(-0.5) == "0.00%"
    assert smart_format(-5) == "#,0.00"


def test_format_key_recognises_every_supported_currency_symbol():
    from aibi_toolkit.measure import currency_format, format_key_from_format

    for code in ("USD", "EUR", "GBP", "INR"):
        assert format_key_from_format(currency_format(code)) == "currency", code
    assert format_key_from_format("0.0%") == "percent"
    assert format_key_from_format("#,0") == "number"


def test_format_builders_reject_negative_decimals():
    import pytest

    from aibi_toolkit.measure import currency_format, percent_format, thousands_format

    for build in (percent_format, thousands_format, lambda d: currency_format("USD", d)):
        with pytest.raises(ValueError, match="decimals must be non-negative"):
            build(-1)
    assert percent_format(0) == "0%"
    assert thousands_format(0) == "#,0"
    assert currency_format("USD", 0) == "$#,0"


def test_format_report_matches_sum_case_insensitively_and_ignores_leading_whitespace(tmp_path):
    from aibi_toolkit.measure import format_report

    model = {"tables": [{"name": "Sales", "measures": [
        {"name": "lower", "expression": "sum([x])"},
        {"name": "padded", "expression": "  SUM([x])"},
        {"name": "upper", "expression": "SUM([x])"},
        {"name": "non_sum", "expression": "AVERAGE([x])"},
    ]}]}
    out = tmp_path / "formats.csv"
    format_report(model, out)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines == [
        "table,name,suggested_format",
        'Sales,lower,"#,0.00"',
        'Sales,padded,"#,0.00"',
        'Sales,upper,"#,0.00"',
    ]


def test_format_report_requires_a_sum_call(tmp_path):
    from aibi_toolkit.measure import format_report

    model = {"tables": [{"name": "Sales", "measures": [
        {"name": "sumx", "expression": "SUMX(Sales, [x])"},
        {"name": "summarize", "expression": "SUMMARIZE(Sales, [A])"},
        {"name": "no_call", "expression": "SUM"},
        {"name": "padded_call", "expression": "  sum ([x])"},
    ]}]}
    out = tmp_path / "formats.csv"
    format_report(model, out)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines == [
        "table,name,suggested_format",
        'Sales,padded_call,"#,0.00"',
    ]
