"""Per-project config for aibi-toolkit (TOML)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10: stdlib tomllib landed in 3.11
    tomllib = None  # type: ignore[assignment]

DEFAULTS: dict[str, str | int] = {
    "max_name_length": 64,
    "default_currency": "USD",
    "percent_decimals": 1,
}


class ConfigError(ValueError):
    """The config file exists but cannot be parsed."""


def _strip_comment(raw: str) -> str:
    """Drop a trailing `# comment`, ignoring hashes inside quoted values."""
    quote: str | None = None
    for index, ch in enumerate(raw):
        if quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "#":
            return raw[:index]
    return raw


def _parse_simple_toml(text: str) -> dict[str, Any]:
    """Minimal [section] key = value parser for when tomllib is unavailable."""
    data: dict[str, dict[str, Any]] = {}
    section: str | None = None
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line:
            continue
        if line.startswith("[") and not line.endswith("]"):
            raise ValueError(f"unterminated table header: {line!r}")
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            data.setdefault(section, {})
        elif "=" in line and section is not None:
            key, value = (part.strip() for part in line.split("=", 1))
            parsed: Any
            if value.startswith(("'", '"')):
                parsed = value[1:-1]
            elif value.lower() in ("true", "false"):
                parsed = value.lower() == "true"
            else:
                try:
                    parsed = int(value)
                except ValueError:
                    parsed = value
            data[section][key] = parsed
    return data


def load_config(path: str | Path) -> dict[str, str | int]:
    """Load aibi config from TOML, falling back to defaults."""
    p = Path(path)
    if not p.exists():
        return dict(DEFAULTS)
    text = p.read_text(encoding="utf-8-sig")
    try:
        data = tomllib.loads(text) if tomllib is not None else _parse_simple_toml(text)
    except ValueError as exc:  # tomllib.TOMLDecodeError is a ValueError
        raise ConfigError(f"{p}: invalid TOML ({exc})") from exc
    section = data.get("aibi", {})
    if not isinstance(section, dict):
        raise ConfigError(f"{p}: [aibi] must be a table")
    return {**DEFAULTS, **section}


def validate_config(cfg: dict[str, Any]) -> list[str]:
    """Return human-readable config errors (empty = valid)."""
    errors: list[str] = []
    if (
        isinstance(cfg.get("max_name_length"), bool)
        or not isinstance(cfg.get("max_name_length"), int)
        or cfg["max_name_length"] < 1
    ):
        errors.append("max_name_length must be a positive integer")
    if cfg.get("default_currency") not in ("USD", "EUR", "GBP", "INR"):
        errors.append("default_currency must be one of USD/EUR/GBP/INR")
    if (
        isinstance(cfg.get("percent_decimals"), bool)
        or not isinstance(cfg.get("percent_decimals"), int)
        or not 0 <= cfg["percent_decimals"] <= 4
    ):
        errors.append("percent_decimals must be an integer 0-4")
    return errors


def default_config_toml() -> str:
    """Render a starter aibi.toml for users."""
    lines = ["[aibi]"]
    lines += [f"{k} = {v!r}" for k, v in DEFAULTS.items()]
    return "\n".join(lines) + "\n"
