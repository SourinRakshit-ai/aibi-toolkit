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


def test_mermaid_er_sanitises_special_characters():
    from aibi_toolkit.diagram import mermaid_er

    text = mermaid_er({
        "relationships": [{"fromTable": "A|B", "toTable": "C}D"}]
    })
    assert "A_B ||--o{ C_D : has" in text
    assert "A|B" not in text
    assert "C}D" not in text


def test_mermaid_er_tolerates_null_relationship_endpoints():
    text = mermaid_er({"relationships": [
        {"fromTable": None, "toTable": "Date"},
        {"fromTable": "Sales", "toTable": None},
    ]})
    assert text.splitlines()[0] == "erDiagram"
    assert len(text.splitlines()) == 3


def test_mermaid_er_keeps_colliding_table_names_distinct():
    text = mermaid_er({"relationships": [
        {"fromTable": "Sales Data", "toTable": "Date"},
        {"fromTable": "Sales-Data", "toTable": "Date"},
        {"fromTable": "Sales Data", "toTable": "Sales-Data"},
    ]})
    assert text.splitlines()[1:] == [
        "    Sales_Data ||--o{ Date : has",
        "    Sales_Data_2 ||--o{ Date : has",
        "    Sales_Data ||--o{ Sales_Data_2 : has",
    ]


def test_mermaid_tables_matches_relationship_endpoints_case_insensitively():
    from aibi_toolkit.diagram import mermaid_tables

    model = {
        "tables": [{"name": "Sales"}, {"name": "Date"}, {"name": "sales"}],
        "relationships": [
            {"fromTable": "sales", "toTable": "DATE"},
            {"fromTable": "Sales", "toTable": "date"},
            {"fromTable": "Sales", "toTable": "Missing"},
            {"fromTable": None, "toTable": "Date"},
        ],
    }
    text = mermaid_tables(model)
    assert "T0 --> T1" in text
    assert "T2 --> T1" not in text
    assert text.count("-->") == 2
