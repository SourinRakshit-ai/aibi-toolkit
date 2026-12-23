from __future__ import annotations

from .metadata import Model, name_of

"""Mermaid ER-diagram export of model relationships."""

def mermaid_er(model: Model) -> str:
    """Render relationships as a mermaid erDiagram block."""
    lines = ["erDiagram"]
    ids: dict[str, str] = {}

    def ident(name: str) -> str:
        """Safe identifier, kept unique when two names sanitize alike."""
        if name not in ids:
            base = candidate = _safe(name)
            suffix = 2
            while candidate in ids.values():
                candidate = f"{base}_{suffix}"
                suffix += 1
            ids[name] = candidate
        return ids[name]

    for r in model.get("relationships", []):
        f = ident(str(r.get("fromTable") or "?"))
        t = ident(str(r.get("toTable") or "?"))
        lines.append(f"    {f} ||--o{{ {t} : has")
    return "\n".join(lines)

def _safe(name: str) -> str:
    """Map a model name to a Mermaid-safe identifier."""
    cleaned = "".join(
        ch if (ch.isalnum() or ch == "_") else "_" for ch in name
    )
    return cleaned or "Unknown"

def mermaid_tables(model: Model, limit: int = 20) -> str:
    """Render the first N tables as a mermaid graph for top-level shape."""
    lines = ["graph TD"]
    shown = model.get("tables", [])[:limit]
    for i, t in enumerate(shown):
        lines.append(f"    T{i}[{_safe(name_of(t))}]")
    names = [name_of(x) for x in shown]
    for r in model.get("relationships", []):
        source, target = r.get("fromTable"), r.get("toTable")
        if source in names and target in names:
            lines.append(f"    T{names.index(source)} --> T{names.index(target)}")
    return "\n".join(lines)
