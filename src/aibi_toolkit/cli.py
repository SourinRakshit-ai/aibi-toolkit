"""Command-line interface for aibi-toolkit."""

from __future__ import annotations

import argparse
import sys

COMMANDS = (
    ("summary", "Print model summary counts"),
    ("tables", "List tables in a model"),
    ("audit", "Run measure hygiene audit"),
    ("lint", "Lint DAX expressions"),
    ("diagram", "Print mermaid ER diagram"),
    ("fix", "Propose/apply naming and format fixes"),
    ("profile", "Expression complexity profile"),
    ("export", "Export measures to CSV"),
    ("diff", "Compare two exported measure CSVs"),
    ("report", "Write a markdown audit report"),
    ("synth", "Generate a sample model JSON"),
    ("explain", "Explain one lint rule (no argument lists them all)"),
)

# Commands where args.model is an input and args.out is a write target.
WRITE_TARGETS = ("export", "report")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aibi", description=__doc__)
    parser.add_argument("--version", action="version", version=f"aibi-toolkit {__import__('aibi_toolkit').__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd, help_text in COMMANDS:
        s = sub.add_parser(cmd, help=help_text)
        if cmd == "synth":
            s.add_argument("out")
            s.add_argument("--tables", type=int, default=3, help="number of tables in the sample model")
            continue
        if cmd == "diff":
            s.add_argument("old", help="earlier measures CSV (from `aibi export`)")
            s.add_argument("new", help="later measures CSV")
            s.add_argument("--json", action="store_true", help="emit machine-readable JSON instead of text")
            continue
        if cmd == "explain":
            s.add_argument("rule", nargs="?", help="rule name (omit to list all)")
            s.add_argument("--json", action="store_true", help="emit JSON")
            continue
        if cmd == "audit":
            s.add_argument("--rule", action="append", metavar="NAME",
                           help="report only this audit category (repeatable; case-insensitive)")
            s.add_argument("--fail-under", type=int, metavar="SCORE",
                           help="exit 1 only when the score is below SCORE (0-100)")
        if cmd == "lint":
            s.add_argument("model", nargs="?", help="model path (omit with --list-rules)")
            s.add_argument("--list-rules", action="store_true", help="print the lint rule inventory and exit")
            s.add_argument("--rule", action="append", metavar="NAME",
                           help="run only this rule (repeatable; case-insensitive)")
            s.add_argument("--exclude-rule", action="append", metavar="NAME",
                           help="skip this rule (repeatable; case-insensitive; wins over --rule)")
            s.add_argument("--sarif", action="store_true", help="emit SARIF 2.1.0 for code scanning (exit 0)")
            s.add_argument("--json", action="store_true", help="emit machine-readable JSON instead of text")
            continue
        s.add_argument("model")
        if cmd in WRITE_TARGETS:
            s.add_argument("out")
        if cmd == "fix":
            s.add_argument("--dry-run", action="store_true", help="print findings without applying")
        if cmd == "report":
            s.add_argument("--rule", action="append", metavar="NAME",
                           help="include only this audit category (repeatable; case-insensitive)")
            s.add_argument("--title", metavar="TEXT", help="heading for the report (default: Model Audit Report)")
        if cmd in ("audit", "lint", "profile", "summary", "tables"):
            s.add_argument("--json", action="store_true", help="emit machine-readable JSON instead of text")
    args = parser.parse_args(argv)
    return _dispatch(args)


def _dispatch(args: argparse.Namespace) -> int:
    from . import cli_internal
    json_flag = getattr(args, "json", False)
    if args.command == "summary":
        from aibi_toolkit.metadata import model_summary

        from . import cli_internal
        s = model_summary(cli_internal._model(args.model))
        if json_flag:
            import json
            print(json.dumps(s))
        else:
            print(
                f"tables={s['tables']} measures={s['measures']} "
                f"columns={s['columns']} relationships={s['relationships']}"
            )
        return 0
    if args.command == "tables":
        from aibi_toolkit.metadata import list_tables

        from . import cli_internal
        tables = list_tables(cli_internal._model(args.model))
        if json_flag:
            import json
            print(json.dumps(tables))
        else:
            for t in tables:
                print(t)
        return 0
    if args.command == "audit":
        return cli_internal.cmd_audit(
            args.model,
            json_out=json_flag,
            rule_names=getattr(args, "rule", None),
            fail_under=getattr(args, "fail_under", None),
        )
    if args.command == "lint":
        if getattr(args, "list_rules", False):
            return cli_internal.cmd_list_rules(json_out=json_flag)
        if not getattr(args, "model", None):
            print("aibi: lint needs a model path (or --list-rules)", file=sys.stderr)
            return 2
        return cli_internal.cmd_lint(
            args.model,
            json_out=json_flag,
            sarif=getattr(args, "sarif", False),
            rule_names=getattr(args, "rule", None),
            exclude_names=getattr(args, "exclude_rule", None),
        )
    if args.command == "explain":
        return cli_internal.cmd_explain(args.rule, json_out=json_flag)
    if args.command == "export":
        return cli_internal.cmd_export(args.model, args.out)
    if args.command == "diagram":
        return cli_internal.cmd_diagram(args.model)
    if args.command == "diff":
        return cli_internal.cmd_diff(args.old, args.new, json_out=json_flag)
    if args.command == "fix":
        return cli_internal.cmd_fix(args.model, args.dry_run)
    if args.command == "report":
        return cli_internal.cmd_report(
            args.model,
            args.out,
            rule_names=getattr(args, "rule", None),
            title=getattr(args, "title", None),
        )
    if args.command == "synth":
        if args.tables < 1:
            print("aibi: --tables must be at least 1", file=sys.stderr)
            return 2
        return cli_internal.cmd_synth(args.out, args.tables)
    if args.command == "profile":
        return cli_internal.cmd_profile(args.model, json_out=json_flag)
    return 0

if __name__ == "__main__":
    sys.exit(main())
