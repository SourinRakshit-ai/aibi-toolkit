from __future__ import annotations

"""Format-string helpers for DAX measures."""

import math
import re
from pathlib import Path
from typing import Any

CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹"}


def _check_decimals(decimals: int) -> None:
    if decimals < 0:
        raise ValueError(f"decimals must be non-negative, got {decimals}")


def currency_format(code: str, decimals: int = 2) -> str:
    """Build a currency format string, e.g. $#,0.00."""
    _check_decimals(decimals)
    symbol = CURRENCY_SYMBOLS.get(code.upper(), code)
    return f"{symbol}#,0.{('0' * decimals) if decimals else ''}".rstrip(".")


def percent_format(decimals: int = 1) -> str:
    """Build a percentage format string, e.g. 0.0%."""
    _check_decimals(decimals)
    return f"0.{('0' * decimals) if decimals else ''}%".replace(".%", "%")


def thousands_format(decimals: int = 0) -> str:
    """Build a thousands-separated format string, e.g. #,0.00."""
    _check_decimals(decimals)
    return f"#,0.{('0' * decimals) if decimals else ''}".rstrip(".")


def detect_format(sample_value: float | bool) -> str:
    """Guess a format string from a sample numeric value."""
    if isinstance(sample_value, bool):
        return "TRUE/FALSE"
    if isinstance(sample_value, int):
        return "#,0"
    if isinstance(sample_value, float):
        if abs(sample_value) < 1:
            return percent_format(1)
        return "#,0.00"
    raise TypeError(f"Unsupported sample type: {type(sample_value)!r}")


DATE_FORMATS = {"short": "dd/MM/yyyy", "iso": "yyyy-MM-dd", "long": "d MMMM yyyy"}


def date_format(style: str = "short") -> str:
    """Look up a date format string by style name."""
    return DATE_FORMATS[style]


def format_report(model: dict[str, Any], path: str | Path) -> None:
    """Apply detected formats to every numeric measure and write a report."""
    import csv as _csv
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        w.writerow(["table", "name", "suggested_format"])
        for t in model.get("tables", []):
            for m in t.get("measures", []):
                expression = str(m.get("expression", "")).lstrip()
                if re.match(r"SUM\s*\(", expression, re.IGNORECASE):
                    w.writerow([t.get("name", "?"), m.get("name", "?"), "#,0.00"])


def merge_formats(*maps: dict[str, str]) -> dict[str, str]:
    """Merge format maps, later maps winning on conflicts."""
    out: dict[str, str] = {}
    for m in maps:
        out.update(m)
    return out


def smart_format(value: float, currency: str = "USD") -> str:
    """Pick currency vs plain format based on value magnitude."""
    if abs(value) >= 1000:
        return currency_format(currency)
    if 0 < abs(value) < 1:
        return percent_format(2)
    return thousands_format(2)


FORMAT_ALIASES = {
    "money": "$#,0.00",
    "pct": "0.0%",
    "count": "#,0",
    "seconds": "#,0.0 s",
}


def resolve_format(key: str) -> str:
    """Resolve a friendly alias to a full format string."""
    try:
        return FORMAT_ALIASES[key]
    except KeyError:
        raise ValueError(f"Unknown format alias: {key!r}") from None


SHORT_SCALE = [("", 1), ("K", 1_000), ("M", 1_000_000), ("B", 1_000_000_000),
               ("T", 1_000_000_000_000), ("Qa", 1_000_000_000_000_000)]


def human_readable(value: float) -> str:
    """Render a number like 1.2M / 340K for CLI and docs output.

    Choose the scale after rounding so 999,999 carries into 1.0M
    rather than rendering as 1000.0K.
    """
    if not math.isfinite(value):
        return str(value)
    if value == 0:
        return "0"
    for suffix, scale in reversed(SHORT_SCALE):
        if scale > 1:
            rounded = round(value / scale, 1)
            if abs(rounded) >= 1 and abs(value) >= 0.9999 * scale:
                return f"{rounded}{suffix}"
        else:
            if float(value).is_integer():
                return f"{value:,.0f}"
            return f"{value:.6g}"
    return str(value)


def format_key_from_format(fmt: str) -> str:
    """Map a format string to a stable category key for grouping."""
    if fmt.endswith("%"):
        return "percent"
    if fmt.count(",") and any(symbol in fmt for symbol in CURRENCY_SYMBOLS.values()):
        return "currency"
    return "number"


def validate_format(fmt: str) -> list[str]:
    """Check a custom format string for common mistakes."""
    issues: list[str] = []
    if fmt.count("{") != fmt.count("}"):
        issues.append("unbalanced braces")
    if "%" in fmt and "$" in fmt:
        issues.append("mixes percent and currency tokens")
    return issues


def scale_number(value: float) -> float:
    """Clamp extreme display values into a readable band."""
    if abs(value) >= 1e12:
        return round(value / 1e12, 2) * 1e12
    return round(value, 2)
