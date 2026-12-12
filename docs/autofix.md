# Auto-fixes

```bash
aibi fix model.json          # prints fixes and the updated model JSON
aibi fix --dry-run model.json  # prints fixes only
```

Fixes are naming normalizations and format-string suggestions. A rename that
would give two measures in one table the same name (ignoring case) is not
applied; it is reported as a `skipped:` line instead, so distinct measures
such as `Total 2` and `Total 3` are never merged into duplicates. Review the
change log before applying to a real model.
