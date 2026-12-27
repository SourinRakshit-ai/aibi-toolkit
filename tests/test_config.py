from aibi_toolkit.config import load_config, validate_config


def test_defaults(tmp_path):
    cfg = load_config(tmp_path / "missing.toml")
    assert cfg["default_currency"] == "USD"


def test_validate_ok():
    assert validate_config(load_config("/nonexistent")) == []


def test_validate_bad():
    assert validate_config({"max_name_length": -1})


def test_fallback_parser():
    from aibi_toolkit.config import _parse_simple_toml
    data = _parse_simple_toml('[aibi]\nmax_name_length = 32  # inline comment\nflag = true\nname = "x"\n')
    assert data["aibi"]["max_name_length"] == 32
    assert data["aibi"]["flag"] is True
    assert data["aibi"]["name"] == "x"


def test_load_config_without_tomllib(tmp_path, monkeypatch):
    from aibi_toolkit import config
    monkeypatch.setattr(config, "tomllib", None)
    p = tmp_path / "aibi.toml"
    p.write_text('[aibi]\nmax_name_length = 32\n', encoding="utf-8")
    assert config.load_config(p)["max_name_length"] == 32


def test_starter_toml():
    from aibi_toolkit.config import default_config_toml
    assert "[aibi]" in default_config_toml()


def test_booleans_are_not_valid_integer_settings():
    from aibi_toolkit.config import validate_config

    base = {"max_name_length": 64, "default_currency": "USD", "percent_decimals": 1}
    assert validate_config({**base, "max_name_length": True}) == [
        "max_name_length must be a positive integer"
    ]
    assert validate_config({**base, "percent_decimals": False}) == [
        "percent_decimals must be an integer 0-4"
    ]


def test_fallback_toml_keeps_hashes_inside_quoted_values():
    from aibi_toolkit.config import _parse_simple_toml

    data = _parse_simple_toml(
        '[aibi]\nname = "a # b"  # trailing note\npath = \'x#y\'\nsize = 64 # comment\n'
    )
    assert data["aibi"] == {"name": "a # b", "path": "x#y", "size": 64}


def test_load_config_reads_a_utf8_bom(tmp_path):
    p = tmp_path / "aibi.toml"
    p.write_bytes(b"\xef\xbb\xbf[aibi]\nmax_name_length = 32\n")
    assert load_config(p)["max_name_length"] == 32


def test_load_config_reports_malformed_toml_as_config_error(tmp_path):
    import pytest

    from aibi_toolkit.config import ConfigError

    p = tmp_path / "aibi.toml"
    p.write_text("[aibi\nmax_name_length = ", encoding="utf-8")
    with pytest.raises(ConfigError) as exc:
        load_config(p)
    assert str(p) in str(exc.value)


def test_load_config_rejects_a_non_table_aibi_section(tmp_path, monkeypatch):
    import pytest

    from aibi_toolkit import config
    from aibi_toolkit.config import ConfigError

    p = tmp_path / "aibi.toml"
    p.write_text('aibi = "oops"\n', encoding="utf-8")
    if config.tomllib is None:
        monkeypatch.setattr(config, "_parse_simple_toml", lambda _text: {"aibi": "oops"})
    with pytest.raises(ConfigError, match="must be a table") as exc:
        config.load_config(p)
    assert str(p) in str(exc.value)


def test_fallback_parser_reports_malformed_toml_as_config_error(tmp_path, monkeypatch):
    import pytest

    from aibi_toolkit import config

    monkeypatch.setattr(config, "tomllib", None)
    p = tmp_path / "aibi.toml"
    p.write_text("[aibi\nmax_name_length = ", encoding="utf-8")
    with pytest.raises(config.ConfigError) as exc:
        config.load_config(p)
    assert str(p) in str(exc.value)
