"""Completion scripts are generated from the parser, so they cannot drift."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from aibi_toolkit.cli import COMMANDS, build_parser, main
from aibi_toolkit.completions import SHELLS, option_strings, script, subcommands
from aibi_toolkit.lint import RULES
from aibi_toolkit.report import MEASURE_CATEGORIES


@pytest.mark.parametrize("shell", SHELLS)
def test_every_script_names_every_subcommand_flag_and_rule(shell):
    text = script(shell, build_parser())
    for name, _ in COMMANDS:
        assert name in text, (shell, name)
    for option in option_strings(subcommands(build_parser())["lint"]):
        if option.startswith("--"):
            flag = option if shell != "fish" else option[2:]
            assert flag in text, (shell, option)
    for rule in RULES:
        assert rule.name in text, (shell, rule.name)
    for category in MEASURE_CATEGORIES:
        assert category in text, (shell, category)


@pytest.mark.parametrize("shell", SHELLS)
def test_new_flags_and_the_diff_command_are_completable(shell):
    text = script(shell, build_parser())
    marker = "exclude-rule" if shell == "fish" else "--exclude-rule"
    assert marker in text and "fail-under" in text and "diff" in text


def test_main_prints_each_script(capsys):
    for shell in SHELLS:
        assert main(["--completions", shell]) == 0
        assert capsys.readouterr().out == script(shell, build_parser())


def test_unknown_or_missing_shell_exits_two(capsys):
    assert main(["--completions", "tcsh"]) == 2
    err = capsys.readouterr().err
    assert "unsupported shell 'tcsh'" in err and "bash, zsh, fish" in err
    assert main(["--completions"]) == 2
    assert "needs a shell" in capsys.readouterr().err


def test_a_missing_command_is_still_a_usage_error(capsys):
    assert main([]) == 2
    assert "the following arguments are required: command" in capsys.readouterr().err


def test_script_rejects_unknown_shells():
    with pytest.raises(ValueError, match="unsupported shell"):
        script("tcsh", build_parser())


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not installed")
def test_bash_script_parses_and_completes_rule_names(tmp_path):
    path = tmp_path / "aibi.bash"
    path.write_text(script("bash", build_parser()), encoding="utf-8")
    assert subprocess.run(["bash", "-n", str(path)], check=False).returncode == 0
    probe = (
        f'source "{path}"\n'
        't(){ COMP_WORDS=("$@"); COMP_CWORD=$((${#COMP_WORDS[@]}-1)); COMPREPLY=(); '
        '_aibi_complete; echo "${COMPREPLY[*]}"; }\n'
        "t aibi lint --exclude-rule raw_\n"
        "t aibi di\n"
        "t aibi explain double_n\n"
    )
    out = subprocess.run(["bash", "-c", probe], capture_output=True, text=True, check=True)
    assert out.stdout.splitlines() == ["raw_division", "diagram diff", "double_negation"]
