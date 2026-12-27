# CLI reference

Every command takes a model path first. A model path may be either:

- a shared-schema JSON dump (`model.json` produced by your model tool), or
- a `.pbip`-style TMDL directory — a project root, a `*.Dataset` folder, or
  a bare `definition/` directory. `definition/tables/*.tmdl` feeds the table
  list; `definition/relationships.tmdl` feeds the relationship checks.

Output-oriented commands (`export`, `report`, `lint`, `fix`, `profile`,
`summary`, `tables`, `audit`, `diagram`) are described here. `synth`
generates a sample model instead of reading one.

## `aibi --completions bash|zsh|fish`

Prints a completion script on stdout and exits 0 — subcommands, every flag, and
rule names after `lint --rule` / `--exclude-rule` and for `explain`, and
category names after `audit --rule` / `report --rule`. The scripts are generated
from the parser itself, so a new flag or command is completable the moment it
exists. Anything that is not a name (model and CSV paths) keeps normal filename
completion. An unknown shell (or none) exits 2 with usage and the three names:

```
$ aibi --completions tcsh
usage: aibi [-h] [--version] [--completions [SHELL]]
            {summary,tables,audit,lint,diagram,fix,profile,export,diff,report,synth,explain} ...
aibi: error: --completions unsupported shell 'tcsh' — one of: bash, zsh, fish
```

- **bash** — `aibi --completions bash > ~/.local/share/bash-completion/completions/aibi`
- **zsh** — `aibi --completions zsh > ~/.zfunc/_aibi`, with `fpath=(~/.zfunc $fpath)`
  before `compinit`
- **fish** — `aibi --completions fish > ~/.config/fish/completions/aibi.fish`

## Summary

```bash
$ aibi summary model.json
tables=4 measures=8 columns=4 relationships=3

$ aibi summary model.json --json
{"tables": 4, "measures": 8, "columns": 4, "relationships": 3}
```

Prints one line: `tables=N measures=N columns=N relationships=N`. `tables`
counts table objects; `measures` counts measure objects; `columns` counts
columns in table objects; `relationships` counts relationship objects (zero
when the dump has none). `--json` prints the same data as
`{"tables": 4, "measures": 8, "columns": 4, "relationships": 3}`.

### Exit codes

- `0` — model loaded, line printed.
- `2` — model path missing, non-JSON, or top-level shape not an object.

## Tables

```bash
$ aibi tables model.json
Sales
Customer
Product
Date

$ aibi tables model.json --json
["Sales", "Customer", "Product", "Date"]
```

One table name per line, in persisted order. `--json` prints
`["Sales", "Customer", "Product", "Date"]` (a JSON array, in the same order).

### Exit codes

- `0` — model loaded, list printed.
- `2` — model path missing, non-JSON, or top-level shape not an object.

## Audit

```bash
$ aibi audit model.json
[missing_format] Measure 1
[duplicate_names] Measure 1
score=38
```

Findings are `[category] measure name`, one per line, then `score=N/100` at
the bottom. Categories: `missing_format` (no `formatString`), `duplicate_names`
(case-insensitive duplicate measure names), `long_names` (over 64 chars).

`--json` prints `{"score": 38, "findings": {category: [names]}}` instead of
the text output — same content, easier to parse in CI.

`--rule NAME` (repeatable, case-insensitive) limits the report to one or
more categories, so a CI gate that only checks format strings does not have
to parse unrelated findings. The score is recomputed from the selected
categories over all measures. Unknown names exit 2 and list the valid
categories on stderr:

```
$ aibi audit model.json --rule missing_format
[missing_format] Measure 1
[missing_format] Measure 1
[missing_format] Measure 2
score=75
```

`--fail-under SCORE` turns the audit into a score gate for CI: exit 1 only
when the score is below `SCORE` (0-100), and exit 0 otherwise even when
findings exist. Findings and the score are still printed, and a score equal to
`SCORE` passes. A value outside 0-100 exits 2:

For a model scoring 42, `--fail-under 40` exits 0 and `--fail-under 70`
exits 1, printing the same findings and `score=42` either way.

### Exit codes

- `1` — at least one finding (or, with `--fail-under`, a score below the
  threshold).
- `0` — model loaded and clean; the report prints `score=100` and no
  `[category]` lines. With `--fail-under`, any score at or above the
  threshold.
- `2` — unreadable model, unknown `--rule`, or `--fail-under` outside 0-100.

## Lint

```bash
$ aibi lint model.json
[lint] Measure name: use DIVIDE instead of / to guard divide-by-zero
```

`aibi lint` is the DAX-oriented static check. Findings are `[lint] measure
name: <reason>`. No output means the sample passed every check — return code
is then `0`.

`--json` prints `{"lint": {measure_name: [reasons]}}` for machine reading.
`--list-rules` prints the rule inventory (name and rewrite message) and exits
0 without reading a model; `--list-rules --json` emits
`[{"name": ..., "message": ...}]`. `--rule NAME` is repeatable and runs only
the named rules (case-insensitive); an unknown name exits 2 with the
inventory on stderr. It composes with text, JSON and SARIF output — a
SARIF driver's rule inventory narrows to the selected rules.

`--exclude-rule NAME` is the inverse: repeatable, case-insensitive, and it
wins over `--rule` when both name the same rule. Unknown names exit 2 with the
same inventory message. Use it to skip one noisy rule without naming the rest;
SARIF output narrows to the effective set.

### Exit codes

- `1` — at least one finding.
- `0` — no findings.

## Fix

```bash
$ aibi fix model.json
fixed: measure 'Measure 1' -> 'Measure'
fixed: format for 'Measure' -> $#,0.00
```

Normalises what the audit would flag — names (snake_case/kebab/collapse),
format strings, extras in the dump. `--dry-run` prints each proposed fix
without touching anything.

### Exit codes

- `0` — fixes were proposed (or applied when `--dry-run` is omitted; same count).
- `1` — nothing to fix.
- `2` — model path missing.

## Profile

```bash
$ aibi profile model.json
count=8 avg=0.0 max=0
```

Expression-complexity profile. `count` / `avg` / `max` are counts of DAX
weight; heavier measures matter more in review. `--json` exposes `{"count":
N, "avg": N, "max": N, "heavy": [names]}` for tooling.

### Exit codes

- `0` — model loaded.
- `2` — model path missing.

## Export

```bash
$ aibi export model.json out.csv
exported 8 measures to out.csv
```

Writes CSV with columns `table,name,expression,formatString`. Unwrapped
measure rows carry their enclosing table in the left column.

### Exit codes

- `0` — CSV written.
- `2` — model path missing, or output path unwritable. One-line reason on
  stderr; never a traceback.

## Diff

```bash
$ aibi export old.json old.csv
$ aibi export new.json new.csv
$ aibi diff old.csv new.csv
+ Sales.New
- Sales.Old
~ Sales.Total
```

Compares two measure inventories written by `aibi export`: `+` added, `-`
removed, `~` changed (same table and name, different expression or format
string). `--json` prints `{"added": [...], "removed": [...], "changed": [...]}`
with `Table.Measure` labels.

### Exit codes

- `0` — the inventories are identical.
- `1` — at least one measure was added, removed or changed.
- `2` — a CSV is missing, unreadable or lacks `table`, `name` or `expression`;
  one line on stderr naming the file.

## Report

```bash
$ aibi report model.json out.md
report written to out.md
```

Markdown report: `# Model Audit Report`, score, tables/measures, measure
findings, table findings (empty tables, bad names), relationship findings
(inactive, bidirectional, missing cardinality), plus an appendix of rules.

`--title TEXT` replaces the `# Model Audit Report` heading, so reports for
several models can carry their own names (`aibi report model.json out.md
--title "Sales model audit"`).

`--rule NAME` (repeatable, case-insensitive) limits the Measure findings table
to the named categories and recomputes the overview score from them. Unknown
names exit 2 with the valid categories on stderr.

### Exit codes

- `0` — report written.
- `2` — model path missing, or output path unwritable. One-line reason on
  stderr; never a traceback.

## Diagram

```bash
$ aibi diagram model.json
erDiagram
    Sales ||--o{ Customer : has
    Sales ||--o{ Product : has
```

Writes a mermaid `erDiagram` to stdout. Paste it into a mermaid-rendered
markdown document or view in the mermaid CLI.

### Exit codes

- `0` — diagram printed.
- `2` — model path missing.

## Synth

```bash
$ aibi synth out.json
sample model written to out.json
```

Writes a small `model.json` suitable as scaffolding, or as a feed for the
other commands. Tables seeded: `Sales`, `Customer`, `Product`, `Date` with
two measures each; larger counts add more dimension tables (`Region`, `Store`,
`Channel`, …) so `--tables N` always writes exactly `N` tables. `N` must be
at least 1, otherwise the command exits 2.

### Exit codes

- `0` — file written.
- `2` — file path unwritable.

## Explain

```bash
$ aibi explain double_negation
double_negation
NOT(NOT(x)) is just x — drop the double wrapper
pattern: (?:\bNOT\s*\(|!)\s*(?:\bNOT\s*\(|!)
```

With no rule name, `aibi explain` prints the same inventory as
`--list-rules` and exits 0. `--json` prints `{"name", "pattern",
"message"}` for one rule, or an array for the inventory. Names are
case-insensitive; an unknown name exits 2 with the inventory on stderr.

### Exit codes

- `0` — rule found (or no name given).
- `2` — unknown rule name.

## Every command at a glance

| Command | Reads model | Writes | Exit codes |
| --- | --- | --- | --- |
| `summary` | yes | stdout | 0 / 2 |
| `tables` | yes | stdout | 0 / 2 |
| `audit` | yes | stdout | 0 / 1 / 2 |
| `lint` | yes | stdout | 0 / 1 / 2 |
| `fix` | yes | stdout / model | 0 / 1 / 2 |
| `profile` | yes | stdout | 0 / 2 |
| `diagram` | yes | stdout | 0 / 2 |
| `export` | yes | CSV | 0 / 2 |
| `diff` | two CSVs | stdout | 0 / 1 / 2 |
| `report` | yes | markdown | 0 / 2 |
| `synth` | no | JSON | 0 / 2 |
| `explain` | no | stdout | 0 / 2 |

## Exit codes (global)

- `0` — the command produced its output (or clean run).
- `1` — findings exist on an audit/lint-style command.
- `2` — usage error. Missing path, non-JSON, wrong top-level shape, or an
  unwritable output path — always one line on stderr, never a traceback.

Every command supports `--help`.
