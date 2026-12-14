"""Internal CLI command implementations, split out for readability."""


import sys

from aibi_toolkit.metadata import Model


def _model(path: str) -> Model:
    """Load a model from disk or exit 2 with a one-line reason."""
    import json

    from .metadata import load_model
    try:
        return load_model(path)
    except FileNotFoundError:
        print(f"aibi: cannot read {path}: no such file or directory", file=sys.stderr)
        raise SystemExit(2)
    except OSError as exc:
        print(f"aibi: cannot read {path}: {exc.strerror or exc}", file=sys.stderr)
        raise SystemExit(2)
    except json.JSONDecodeError as exc:
        print(f"aibi: {path}: not valid JSON ({exc})", file=sys.stderr)
        raise SystemExit(2)
    except (ValueError, TypeError) as exc:
        print(f"aibi: {path}: {exc}", file=sys.stderr)
        raise SystemExit(2)


def cmd_audit(
    model_path: str,
    json_out: bool = False,
    rule_names: list[str] | None = None,
    fail_under: int | None = None,
) -> int:
    import json

    if fail_under is not None and not 0 <= fail_under <= 100:
        print("aibi: --fail-under must be between 0 and 100", file=sys.stderr)
        return 2

    from aibi_toolkit.audit import audit_measures, score_from_findings
    from aibi_toolkit.metadata import list_measures
    model = _model(model_path)
    findings = audit_measures(model)
    if rule_names:
        known = {name.lower(): name for name in findings}
        wanted = [name.strip().lower() for name in rule_names]
        unknown = [name for name in wanted if name not in known]
        if unknown:
            print(
                f"aibi: unknown audit rule {', '.join(unknown)} — one of: {', '.join(findings)}",
                file=sys.stderr,
            )
            return 2
        findings = {known[name]: findings[known[name]] for name in dict.fromkeys(wanted)}
    score = score_from_findings(findings, len(list_measures(model)))
    if fail_under is None:
        failed = any(findings.values())
    else:
        failed = score < fail_under
    if json_out:
        print(json.dumps({"score": score, "findings": findings}, indent=2))
        return 1 if failed else 0
    for category, names in findings.items():
        for n in names:
            print(f"[{category}] {n}")
    print(f"score={score}")
    return 1 if failed else 0


def cmd_lint(
    model_path: str,
    json_out: bool = False,
    sarif: bool = False,
    rule_names: list[str] | None = None,
    exclude_names: list[str] | None = None,
) -> int:
    import json

    from aibi_toolkit.lint import RULES, lint_model_findings
    from aibi_toolkit.sarif import build_sarif

    wanted = {name.strip().lower() for name in rule_names or []}
    excluded = {name.strip().lower() for name in exclude_names or []}
    unknown = (wanted | excluded) - {r.name.lower() for r in RULES}
    if unknown:
        inventory = ", ".join(r.name for r in RULES)
        print(
            f"aibi: unknown rule {', '.join(sorted(unknown))} — one of: {inventory}",
            file=sys.stderr,
        )
        return 2
    rules = tuple(
        r for r in RULES
        if (not wanted or r.name.lower() in wanted) and r.name.lower() not in excluded
    )

    model = _model(model_path)
    allowed = {r.name for r in rules} if (wanted or excluded) else None
    findings = [
        (table, measure, rule, message)
        for table, measure, rule, message in lint_model_findings(model)
        if allowed is None or rule in allowed
    ]

    if sarif:
        if json_out:
            print("aibi: --sarif and --json are mutually exclusive — pick one format", file=sys.stderr)
            return 2
        doc = build_sarif(findings, model_path, model)
        doc["runs"][0]["tool"]["driver"]["rules"] = [
            {"id": r.name, "shortDescription": {"text": r.message}} for r in rules
        ]
        print(json.dumps(doc))
        return 0

    grouped: dict[str, list[str]] = {}
    for _, measure, _, message in findings:
        grouped.setdefault(measure, []).append(message)
    if json_out:
        print(json.dumps({"lint": grouped}, indent=2))
        return 1 if grouped else 0
    for name, issues in grouped.items():
        for issue in issues:
            print(f"[lint] {name}: {issue}")
    return 1 if grouped else 0


def cmd_diff(old_path: str, new_path: str, json_out: bool = False) -> int:
    import csv
    import json

    from aibi_toolkit.csvio import diff_inventories, import_measures

    for path in (old_path, new_path):
        try:
            import_measures(path)
        except OSError as exc:
            print(f"aibi: cannot read {path}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        except (ValueError, UnicodeDecodeError, csv.Error) as exc:
            print(f"aibi: {path}: {exc}", file=sys.stderr)
            return 2
    changes = diff_inventories(old_path, new_path)
    labels = {key: [f"{table}.{name}" for table, name in pairs] for key, pairs in changes.items()}
    if json_out:
        print(json.dumps(labels, indent=2))
    else:
        for symbol, key in (("+", "added"), ("-", "removed"), ("~", "changed")):
            for label in labels[key]:
                print(f"{symbol} {label}")
    return 1 if any(labels.values()) else 0


def cmd_export(model_path: str, out_path: str) -> int:
    from aibi_toolkit.csvio import export_measures
    from aibi_toolkit.metadata import list_measures
    try:
        n = export_measures(list_measures(_model(model_path)), out_path)
    except OSError as exc:
        print(f"aibi: cannot write {out_path}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"exported {n} measures to {out_path}")
    return 0


def cmd_diagram(model_path: str) -> int:
    from aibi_toolkit.diagram import mermaid_er
    print(mermaid_er(_model(model_path)))
    return 0


def cmd_fix(model_path: str, dry_run: bool = False) -> int:
    import json

    from aibi_toolkit.autofix import autofix_model

    model = _model(model_path)
    result = autofix_model(model)
    for c in result["changes"]:
        print(f"fixed: {c}")
    for note in result["skipped"]:
        print(f"skipped: {note}")
    if not dry_run and result["count"]:
        print(json.dumps(model, indent=2))
    return 0 if result["count"] else 1


def cmd_report(
    model_path: str,
    out_path: str,
    rule_names: list[str] | None = None,
    title: str | None = None,
) -> int:
    from aibi_toolkit.report import write_report
    try:
        heading = {"title": title} if title else {}
        write_report(_model(model_path), out_path, rule_names=rule_names, **heading)
    except ValueError as exc:
        print(f"aibi: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"aibi: cannot write {out_path}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"report written to {out_path}")
    return 0


def cmd_synth(out_path: str, tables: int = 3) -> int:
    import json

    from aibi_toolkit.sample import sample_model
    model = sample_model(tables=tables)
    from pathlib import Path
    try:
        Path(out_path).write_text(json.dumps(model, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"aibi: cannot write {out_path}: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"sample model written to {out_path}")
    return 0


def cmd_profile(model_path: str, json_out: bool = False) -> int:
    import json

    from aibi_toolkit.profile import profile_model
    p = profile_model(_model(model_path))
    if json_out:
        print(json.dumps(p, indent=2))
        return 0
    print(f"count={p['count']} avg={p['avg']} max={p['max']}")
    for name in p["heavy"]:
        print(f"[heavy] {name}")
    return 0


def cmd_list_rules(json_out: bool = False) -> int:
    """Print the lint rule catalog with each rule's rewrite message."""
    import json

    from aibi_toolkit.lint import RULES

    if json_out:
        print(json.dumps([{"name": r.name, "message": r.message} for r in RULES]))
    else:
        for rule in RULES:
            print(f"{rule.name:<26}{rule.message}")
    return 0


def cmd_explain(rule_name: str | None, json_out: bool = False) -> int:
    """Explain one lint rule; with no name, print the inventory."""
    import json

    from aibi_toolkit.lint import RULES

    if rule_name is None:
        return cmd_list_rules(json_out=json_out)

    wanted = rule_name.strip().lower()
    match = next((r for r in RULES if r.name.lower() == wanted), None)
    if match is None:
        names = "\n".join(f"  {r.name}" for r in RULES)
        print(f"aibi: unknown rule {rule_name} — one of:\n{names}", file=sys.stderr)
        return 2
    if json_out:
        print(json.dumps({"name": match.name, "pattern": match.pattern, "message": match.message}))
    else:
        print(f"{match.name}\n{match.message}\npattern: {match.pattern}")
    return 0
