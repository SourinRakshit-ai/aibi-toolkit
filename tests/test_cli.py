"""End-to-end tests driving the CLI parser and command dispatch."""

import json

import pytest

from aibi_toolkit.cli import main
from aibi_toolkit.sample import sample_model


@pytest.fixture
def model_path(tmp_path):
    p = tmp_path / "model.json"
    p.write_text(json.dumps(sample_model(tables=3)), encoding="utf-8")
    return str(p)


def dispatch_argv(cmd, model_path, *extra):
    return main([cmd, model_path, *extra])


def test_summary_and_tables(model_path, capsys):
    assert dispatch_argv("summary", model_path) == 0
    assert "tables=3" in capsys.readouterr().out
    assert dispatch_argv("tables", model_path) == 0
    assert "Sales" in capsys.readouterr().out


def test_report_writes_markdown(model_path, tmp_path):
    out = tmp_path / "report.md"
    assert dispatch_argv("report", model_path, str(out)) == 0
    assert out.exists()


def test_synth_writes_model_json(tmp_path):
    out = tmp_path / "demo.json"
    assert main(["synth", str(out), "--tables", "2"]) == 0
    loaded = json.loads(out.read_text())
    assert len(loaded["tables"]) == 2

    out6 = tmp_path / "demo6.json"
    assert main(["synth", str(out6), "--tables", "6"]) == 0
    loaded6 = json.loads(out6.read_text())
    assert len(loaded6["tables"]) == 6
    assert len(loaded6["relationships"]) == 5


def test_export_csv(model_path, tmp_path):
    out = tmp_path / "measures.csv"
    assert dispatch_argv("export", model_path, str(out)) == 0
    assert out.exists()


def test_fix_dry_run_flag_parses(model_path, capsys):
    assert dispatch_argv("fix", model_path, "--dry-run") == 0
    assert "fixed:" in capsys.readouterr().out


def test_audit_and_lint_exit_cleanly(model_path):
    assert dispatch_argv("audit", model_path) in (0, 1)
    assert dispatch_argv("lint", model_path) in (0, 1)


def test_audit_json_output(model_path, capsys):
    import json as _json
    assert dispatch_argv("audit", model_path, "--json") in (0, 1)
    payload = _json.loads(capsys.readouterr().out)
    assert "score" in payload and "findings" in payload
    assert all(isinstance(v, list) for v in payload["findings"].values())


def test_lint_json_output(model_path, capsys):
    import json as _json
    assert dispatch_argv("lint", model_path, "--json") in (0, 1)
    payload = _json.loads(capsys.readouterr().out)
    assert "lint" in payload


def test_profile_json_output(model_path, capsys):
    import json as _json
    assert dispatch_argv("profile", model_path, "--json") == 0
    payload = _json.loads(capsys.readouterr().out)
    assert {"count", "avg", "max", "heavy"} <= set(payload)


def test_version_flag(capsys):
    import pytest as _pytest

    from aibi_toolkit.cli import main as _main
    with _pytest.raises(SystemExit) as e:
        _main(["--version"])
    assert e.value.code == 0
    assert "aibi-toolkit" in capsys.readouterr().out


def test_audit_rule_filter_text_and_json(model_path, capsys):
    assert dispatch_argv("audit", model_path, "--rule", "MISSING_FORMAT") in (0, 1)
    out = capsys.readouterr().out
    assert "[missing_format]" in out
    assert "[duplicate_names]" not in out
    assert dispatch_argv("audit", model_path, "--rule", "missing_format", "--json") in (0, 1)
    payload = json.loads(capsys.readouterr().out)
    assert list(payload["findings"]) == ["missing_format"]


def test_audit_rule_filter_rejects_unknown_names(model_path, capsys):
    assert dispatch_argv("audit", model_path, "--rule", "nope") == 2
    err = capsys.readouterr().err
    assert "unknown audit rule nope" in err
    assert "missing_format" in err and "long_names" in err


def test_report_rejects_unknown_rule(model_path, capsys):
    out = str(model_path) + ".md"
    assert dispatch_argv("report", model_path, out, "--rule", "nope") == 2
    assert "unknown audit rule nope" in capsys.readouterr().err


def test_malformed_model_shapes_exit_two_without_a_traceback(tmp_path, capsys):
    bad = {"tables": [{"name": "T", "measures": ["x"]}]}
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    for command in ("summary", "audit", "lint", "tables"):
        with pytest.raises(SystemExit) as exit_info:
            main([command, str(path)])
        assert exit_info.value.code == 2, command
        assert "tables[0].measures[0] must be an object" in capsys.readouterr().err


def test_lint_without_a_model_path_is_a_usage_error(capsys):
    assert main(["lint"]) == 2
    assert "lint needs a model path" in capsys.readouterr().err

def test_synth_rejects_a_table_count_below_one(tmp_path, capsys):
    out = tmp_path / "demo.json"
    for count in ("0", "-2"):
        assert main(["synth", str(out), "--tables", count]) == 2
        assert "--tables must be at least 1" in capsys.readouterr().err
        assert not out.exists()
    assert main(["synth", str(out), "--tables", "1"]) == 0
    assert out.exists()


def test_nameless_measures_do_not_crash_the_commands(tmp_path, capsys):
    path = tmp_path / "nameless.json"
    path.write_text(json.dumps(
        {"tables": [{"name": "T", "measures": [{"expression": "SUM(x)"}]}]}
    ), encoding="utf-8")
    for command in ("audit", "fix", "lint", "profile", "summary", "tables", "diagram"):
        assert main([command, str(path)]) in (0, 1), command
        capsys.readouterr()


def test_fix_reports_skipped_renames(tmp_path, capsys):
    path = tmp_path / "collide.json"
    path.write_text(json.dumps({"tables": [{"name": "T", "measures": [
        {"name": "Total 2", "formatString": "#,0"},
        {"name": "Total 3", "formatString": "#,0"},
    ]}]}), encoding="utf-8")
    assert main(["fix", str(path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "fixed: measure 'Total 2' -> 'Total'" in out
    assert "skipped: measure 'Total 3' kept" in out


def test_audit_fail_under_gates_on_the_score(model_path, capsys):
    assert dispatch_argv("audit", model_path) == 1
    out = capsys.readouterr().out
    assert "score=42" in out
    assert dispatch_argv("audit", model_path, "--fail-under", "40") == 0
    assert "score=42" in capsys.readouterr().out
    assert dispatch_argv("audit", model_path, "--fail-under", "42") == 0
    capsys.readouterr()
    assert dispatch_argv("audit", model_path, "--fail-under", "43") == 1
    assert "score=42" in capsys.readouterr().out
    assert dispatch_argv("audit", model_path, "--fail-under", "70", "--json") == 1
    assert json.loads(capsys.readouterr().out)["score"] == 42


def test_audit_fail_under_rejects_out_of_range_values(model_path, capsys):
    for value in ("-1", "101"):
        assert dispatch_argv("audit", model_path, "--fail-under", value) == 2
        assert "--fail-under must be between 0 and 100" in capsys.readouterr().err


def test_report_title_sets_the_heading(model_path, tmp_path, capsys):
    out = tmp_path / "titled.md"
    assert dispatch_argv("report", model_path, str(out), "--title", "Sales model audit") == 0
    capsys.readouterr()
    assert out.read_text(encoding="utf-8").splitlines()[0] == "# Sales model audit"
    default = tmp_path / "default.md"
    assert dispatch_argv("report", model_path, str(default)) == 0
    assert default.read_text(encoding="utf-8").splitlines()[0] == "# Model Audit Report"


_DIVIDING_MODEL = {"tables": [{"name": "T", "measures": [
    {"name": "Ratio", "expression": "[a] / [b] + IFERROR([x], 0)"},
]}]}


def _dividing_path(tmp_path):
    path = tmp_path / "dividing.json"
    path.write_text(json.dumps(_DIVIDING_MODEL), encoding="utf-8")
    return str(path)


def test_lint_exclude_rule_skips_named_rules(tmp_path, capsys):
    path = _dividing_path(tmp_path)
    assert main(["lint", path, "--exclude-rule", "RAW_DIVISION"]) == 1
    out = capsys.readouterr().out
    assert "IFERROR" in out and "DIVIDE" not in out
    assert main(["lint", path, "--exclude-rule", "raw_division", "--exclude-rule", "iferror"]) == 0
    capsys.readouterr()


def test_lint_exclude_rule_wins_over_rule_and_narrows_sarif(tmp_path, capsys):
    path = _dividing_path(tmp_path)
    assert main(["lint", path, "--rule", "raw_division", "--exclude-rule", "raw_division"]) == 0
    capsys.readouterr()
    assert main(["lint", path, "--exclude-rule", "raw_division", "--sarif"]) == 0
    doc = json.loads(capsys.readouterr().out)
    ids = [r["id"] for r in doc["runs"][0]["tool"]["driver"]["rules"]]
    assert "raw_division" not in ids and "iferror" in ids
    assert [r["ruleId"] for r in doc["runs"][0]["results"]] == ["iferror"]


def test_lint_exclude_rule_rejects_unknown_names(tmp_path, capsys):
    path = _dividing_path(tmp_path)
    assert main(["lint", path, "--exclude-rule", "nope"]) == 2
    err = capsys.readouterr().err
    assert "unknown rule nope" in err and "raw_division" in err


def test_summary_text_includes_the_relationship_count(model_path, capsys):
    assert dispatch_argv("summary", model_path) == 0
    assert capsys.readouterr().out.strip() == (
        "tables=3 measures=6 columns=3 relationships=2"
    )


def _export_pair(tmp_path):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    old.write_text(json.dumps({"tables": [{"name": "Sales", "measures": [
        {"name": "Total", "expression": "SUM(x)", "formatString": "#,0"},
        {"name": "Old", "expression": "1"},
    ]}]}), encoding="utf-8")
    new.write_text(json.dumps({"tables": [{"name": "Sales", "measures": [
        {"name": "Total", "expression": "SUM(y)", "formatString": "#,0"},
        {"name": "New", "expression": "2"},
    ]}]}), encoding="utf-8")
    for source in (old, new):
        assert main(["export", str(source), str(source.with_suffix(".csv"))]) == 0
    return str(old.with_suffix(".csv")), str(new.with_suffix(".csv"))


def test_diff_prints_added_removed_and_changed(tmp_path, capsys):
    old, new = _export_pair(tmp_path)
    capsys.readouterr()
    assert main(["diff", old, new]) == 1
    assert capsys.readouterr().out.splitlines() == [
        "+ Sales.New", "- Sales.Old", "~ Sales.Total",
    ]
    assert main(["diff", old, new, "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "added": ["Sales.New"], "removed": ["Sales.Old"], "changed": ["Sales.Total"],
    }


def test_diff_of_identical_inventories_is_clean(tmp_path, capsys):
    old, _ = _export_pair(tmp_path)
    capsys.readouterr()
    assert main(["diff", old, old]) == 0
    assert capsys.readouterr().out == ""


def test_diff_reports_unreadable_files(tmp_path, capsys):
    old, _ = _export_pair(tmp_path)
    capsys.readouterr()
    assert main(["diff", old, str(tmp_path / "missing.csv")]) == 2
    assert "cannot read" in capsys.readouterr().err
    broken = tmp_path / "broken.csv"
    broken.write_text("table,name\nSales,X\n", encoding="utf-8")
    assert main(["diff", str(broken), old]) == 2
    err = capsys.readouterr().err
    assert str(broken) in err and "missing required fields" in err


def test_diff_rejects_header_only_csv_missing_required_columns(tmp_path, capsys):
    old, _ = _export_pair(tmp_path)
    capsys.readouterr()
    broken = tmp_path / "header_only.csv"
    broken.write_text("table,name\n", encoding="utf-8")
    assert main(["diff", str(broken), old]) == 2
    err = capsys.readouterr().err
    assert str(broken) in err and "missing required fields" in err


def test_unreadable_model_exits_2_with_one_line(tmp_path, capsys):
    import os

    locked = tmp_path / "locked.json"
    locked.write_text("{}", encoding="utf-8")
    locked.chmod(0)
    folder = tmp_path / "proj"
    (folder / "tables").mkdir(parents=True)
    (folder / "tables" / "bad.tmdl").mkdir()
    sealed = tmp_path / "sealed"
    sealed.mkdir()
    sealed.chmod(0)
    try:
        if os.access(locked, os.R_OK):
            pytest.skip("permissions are not enforced for this user")
        for path in (locked, folder, sealed):
            with pytest.raises(SystemExit) as exc:
                main(["summary", str(path)])
            assert exc.value.code == 2
            err = capsys.readouterr().err
            assert err.startswith("aibi: ")
            assert "Traceback" not in err
            assert len(err.strip().splitlines()) == 1
    finally:
        locked.chmod(0o600)
        sealed.chmod(0o700)


def test_diff_reports_malformed_csv_with_exit_2(tmp_path, capsys):
    huge = tmp_path / "huge.csv"
    huge.write_text("table,name,expression\nT,M," + "x" * 200_000 + "\n", encoding="utf-8")
    assert main(["diff", str(huge), str(huge)]) == 2
    err = capsys.readouterr().err
    assert err.startswith(f"aibi: {huge}")
    assert "Traceback" not in err


def test_diff_rejects_whitespace_only_required_fields(tmp_path, capsys):
    blank = tmp_path / "blank.csv"
    blank.write_text("table,name,expression\n   ,   ,   \n", encoding="utf-8")
    assert main(["diff", str(blank), str(blank)]) == 2
    err = capsys.readouterr().err
    assert err.startswith(f"aibi: {blank}")
    assert "missing required fields" in err
    assert len(err.splitlines()) == 1
    assert "Traceback" not in err
