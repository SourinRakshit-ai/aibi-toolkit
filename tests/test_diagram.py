from aibi_toolkit.diagram import mermaid_er


def test_er():
    model = {"relationships": [{"fromTable": "Sales", "toTable": "Dim"}]}
    out = mermaid_er(model)
    assert out.startswith("erDiagram")
    assert "Sales ||--o{ Dim" in out


def test_mermaid_tables_skips_edges_outside_the_rendered_slice():
    from aibi_toolkit.diagram import mermaid_tables

    model = {
        "tables": [{"name": f"T{i}"} for i in range(25)],
        "relationships": [{"fromTable": "T0", "toTable": "T24"}],
    }
    text = mermaid_tables(model, limit=3)
    assert "T0 --> T24" not in text
    assert "T24" not in text
