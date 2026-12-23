"""Static checks for DAX expressions and measure definitions.

Rules are a data catalog: each has a stable name, a regex pattern and a
message with the concrete rewrite. `lint_dax` projects the catalog into
message strings; `lint_findings` keeps rule attribution for tooling.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from .metadata import Model


class Rule(NamedTuple):
    name: str
    pattern: str
    message: str


RULES: tuple[Rule, ...] = (
    Rule(
        "raw_division",
        r"(?!)",  # handled specially: a slash with no DIVIDE anywhere
        "use DIVIDE instead of / to guard divide-by-zero",
    ),
    Rule(
        "allselected_no_args",
        r"ALLSELECTED\(\)",
        "no-argument ALLSELECTED is ambiguous in visuals",
    ),
    Rule(
        "empty_calculate_filter",
        r"CALCULATE\(\[\]\)",
        "empty CALCULATE filter",
    ),
    Rule(
        "blank_addition",
        (
            r"\bBLANK\s*\(\s*\)\s*\+\s*(?:\[[^\]]+\]|'[^']*'|[A-Za-z_]\w*)"
            r"|(?:\[[^\]]+\]|'[^']*'|[A-Za-z_]\w*)\s*\+\s*BLANK\s*\(\s*\)"
        ),
        "BLANK() + x is x — BLANK is the additive identity; write the other expression directly",
    ),
    Rule(
        "empty_in",
        r"\bIN\s*\{\s*\}",
        "x IN {} is always FALSE — an empty list has no members to match",
    ),
    Rule("iferror", r"\bIFERROR\b", "IFERROR hides real errors; handle specific cases"),
    Rule(
        "countrows_values",
        (
            r"\bCOUNTROWS\s*\(\s*(?:VALUES|DISTINCT)\s*\(\s*"
            r"(?:'[^']*'\s*)?\[[^\]]+\]\s*\)\s*\)"
        ),
        "COUNTROWS over VALUES or DISTINCT of a column is DISTINCTCOUNT(col) — shorter and faster",
    ),
    Rule(
        "if_true_branch",
        r"\bIF\s*\(\s*TRUE\s*\(\s*\)\s*,",
        "IF(TRUE(), x, y) is always x — the condition never branches",
    ),
    Rule(
        "if_false_branch",
        r"\bIF\s*\(\s*FALSE\s*\(\s*\)\s*,",
        "IF(FALSE(), x, y) is always y — the condition never branches",
    ),
    Rule(
        "double_negation",
        r"(?:\bNOT\s*\(|!)\s*(?:\bNOT\s*\(|!)",
        "NOT(NOT(x)) is just x — drop the double wrapper",
    ),
    Rule(
        "nested_trim",
        r"\bTRIM\s*\(\s*TRIM\s*\(",
        "TRIM(TRIM(x)) is just TRIM(x) — one call trims everything the pair can",
    ),
    Rule(
        "nested_upper",
        r"\bUPPER\s*\(\s*UPPER\s*\(",
        "UPPER(UPPER(x)) is just UPPER(x) — UPPER is idempotent",
    ),
    Rule(
        "nested_lower",
        r"\bLOWER\s*\(\s*LOWER\s*\(",
        "LOWER(LOWER(x)) is just LOWER(x) — LOWER is idempotent",
    ),
    Rule(
        "nested_abs",
        r"\bABS\s*\(\s*ABS\s*\(",
        "ABS(ABS(x)) is just ABS(x) — ABS is idempotent",
    ),
    Rule(
        "nested_int",
        r"\bINT\s*\(\s*INT\s*\(",
        "INT(INT(x)) is just INT(x) — INT is idempotent",
    ),
    Rule(
        "distinctcount_values",
        r"\bDISTINCTCOUNT\s*\(\s*VALUES\s*\(",
        "DISTINCTCOUNT(VALUES(x)) is DISTINCTCOUNT(x) — one distinct pass",
    ),
    Rule(
        "true_comparison",
        r"(?<![=<>!])=\s*TRUE\s*\(\s*\)",
        "[flag] = TRUE() is [flag] — the column is already the boolean",
    ),
    Rule(
        "false_comparison",
        r"(?<![=<>!])=\s*FALSE\s*\(\s*\)",
        "[flag] = FALSE() is NOT [flag] — invert the column instead",
    ),
    Rule(
        "abs_impossible",
        r"\bABS\s*\([^()]*\)\s*<\s*0(?![\w.])|(?<![\w.])0\s*>\s*ABS\s*\([^()]*\)",
        "ABS(x) < 0 can never hold — check the sign or drop the condition",
    ),
    Rule(
        "countrows_zero",
        r"\bCOUNTROWS\s*\([^()]*\)\s*=\s*0\b|\b0\s*=\s*COUNTROWS\s*\([^()]*\)",
        "COUNTROWS(t) = 0 is ISEMPTY(t) — one call says the same thing",
    ),
    Rule(
        "blank_equality",
        r"(?<![=<>!])=\s*BLANK\s*\(\s*\)",
        "[x] = BLANK() compares against BLANK instead of asking ISBLANK(x)",
    ),
    Rule(
        "blank_inequality",
        r"<>\s*BLANK\s*\(\s*\)",
        "[x] <> BLANK() compares against BLANK instead of NOT(ISBLANK(x))",
    ),
)

_NON_CODE_RE = re.compile(
    r'"(?:[^"]|"")*"'                  # string literal
    r"|'(?:[^']|'')*'"                    # quoted table name
    r"|\[[^\]]*(?:\]\][^\]]*)*\]"      # bracketed column
    r"|//[^\n]*|--[^\n]*"                 # line comments
    r"|/\*.*?\*/",                       # block comment
    re.DOTALL,
)


def _blank_non_code(expression: str) -> str:
    """Replace literals and comments with placeholder characters of equal length.

    Underscores keep the following-token lookahead in the division rule
    from mistaking a blanked column for a constant or end of expression.
    """
    return _NON_CODE_RE.sub(lambda match: "_" * len(match.group(0)), expression)


_VAR_ASSIGN_RE = re.compile(r"(\bVAR\s+\w+\s*)=", re.IGNORECASE)


def _mask_non_code(expression: str) -> str:
    """Blank the inside of literals, names and comments, keeping their delimiters.

    Rules that match a column reference or quoted table still see its
    shape, but keywords inside a string, comment or name cannot match.
    """

    def mask(match: re.Match[str]) -> str:
        text = match.group(0)
        if text[0] in "\"'[":
            return text[0] + "_" * (len(text) - 2) + text[-1]
        return " " * len(text)

    return _NON_CODE_RE.sub(mask, expression)


# A slash is safe when the denominator starts with a numeric literal (or the
# slash has no denominator at all); anything else can vary with context.
_VARIABLE_SLASH = (
    r"/\s*(?![+-]?\s*(?:(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?![\w.])|[),]|$))"
)

def _strip_divide_calls(code: str) -> str:
    """Remove every DIVIDE(...) call, nested parentheses included."""
    out: list[str] = []
    position = 0
    for match in re.finditer(r"\bDIVIDE\s*\(", code, re.IGNORECASE):
        if match.start() < position:
            continue
        depth, index = 1, match.end()
        while index < len(code) and depth:
            depth += {"(": 1, ")": -1}.get(code[index], 0)
            index += 1
        out.append(code[position:match.start()])
        position = index
    out.append(code[position:])
    return "".join(out)


_COMPILED: tuple[tuple[Rule, re.Pattern[str]], ...] = tuple(
    (rule, re.compile(rule.pattern, re.IGNORECASE)) for rule in RULES
)


def lint_findings(expression: str) -> list[tuple[str, str]]:
    """All findings as (rule name, message) pairs, in catalog order."""
    findings: list[tuple[str, str]] = []
    for rule, compiled in _COMPILED:
        if rule.name == "raw_division":
            # A constant denominator cannot vary with filter context, so
            # it cannot divide by zero — only flag variable denominators.
            code = _blank_non_code(expression)
            stripped = _strip_divide_calls(code)
            variable_slash = re.search(_VARIABLE_SLASH, stripped)
            if variable_slash:
                findings.append((rule.name, rule.message))
        elif rule.name == "empty_in":
            if compiled.search(_blank_non_code(expression)):
                findings.append((rule.name, rule.message))
        elif compiled.search(_VAR_ASSIGN_RE.sub(r"\1 ", _mask_non_code(expression))):
            findings.append((rule.name, rule.message))
    return findings


def lint_dax(expression: str) -> list[str]:
    """Return lint findings for a single DAX expression."""
    return [message for _, message in lint_findings(expression)]


def lint_model_findings(model: Model) -> list[tuple[str, str, str, str]]:
    """Per-measure findings as (table, measure, rule, message) quadruples.

    The table name is needed to build a JSON Pointer into the real dump
    shape (`tables[].measures[]`) for SARIF locations.
    """
    out: list[tuple[str, str, str, str]] = []
    for table in model.get("tables", []):
        table_name = str(table.get("name", "?"))
        for m in table.get("measures", []):
            for rule, message in lint_findings(str(m.get("expression", ""))):
                out.append((table_name, str(m.get("name", "?")), rule, message))
    return out


def lint_model(model: Model) -> dict[str, list[str]]:
    """Lint every measure in the model, grouped by measure name."""
    out: dict[str, list[str]] = {}
    for table, name, _, message in lint_model_findings(model):
        out.setdefault(f"{table}.{name}", []).append(message)
    return out
