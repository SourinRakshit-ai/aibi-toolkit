from aibi_toolkit.integrity import check_cardinality, check_relationships

MODEL = {
    "relationships": [
        {"fromTable": "Sales", "toTable": "Dim", "isActive": False},
        {"fromTable": "A", "toTable": "B", "crossFilterDirection": "both"},
        {"fromTable": "C", "toTable": "D", "cardinality": "manyToOne"},
    ]
}


def test_check_relationships():
    r = check_relationships(MODEL)
    assert r["inactive"] == ["Sales -> Dim"]
    assert r["bidirectional"] == ["A -> B"]


def test_cardinality():
    assert check_cardinality(MODEL) == ["Sales -> Dim", "A -> B"]


def test_orphans():
    from aibi_toolkit.integrity import orphan_tables
    model = {
        "relationships": [{"fromTable": "A", "toTable": "B"}],
        "tables": [
            {"name": "A", "columns": [{"name": "x"}]},
            {"name": "B", "columns": []},
            {"name": "Lone", "columns": [{"name": "y"}]},
            {"name": "Hidden", "columns": []},
        ],
    }
    assert orphan_tables(model) == ["Lone"]


def test_orphan_tables_matches_relationship_names_case_insensitively():
    from aibi_toolkit.integrity import orphan_tables

    model = {
        "relationships": [{"fromTable": "sales", "toTable": "DATE"}],
        "tables": [
            {"name": "Sales", "columns": [{"name": "x"}]},
            {"name": "Date", "columns": [{"name": "d"}]},
            {"name": "Lone", "columns": [{"name": "y"}]},
        ],
    }
    assert orphan_tables(model) == ["Lone"]


def test_role_playing():
    from aibi_toolkit.integrity import role_playing_dimensions
    model = {"relationships": [
        {"fromTable": "Sales", "toTable": "Date"},
        {"fromTable": "Orders", "toTable": "Date"},
    ]}
    assert role_playing_dimensions(model)["Date"] == ["Sales", "Orders"]


def test_role_playing_dimensions_matches_target_names_case_insensitively():
    from aibi_toolkit.integrity import role_playing_dimensions

    model = {"relationships": [
        {"fromTable": "Sales", "toTable": "Date"},
        {"fromTable": "Orders", "toTable": "date"},
    ]}
    assert role_playing_dimensions(model) == {"Date": ["Sales", "Orders"]}


def test_role_playing_dimensions_skips_malformed_targets():
    from aibi_toolkit.integrity import role_playing_dimensions

    model = {"relationships": [
        {"fromTable": "Sales"},
        {"fromTable": "Orders", "toTable": None},
        {"fromTable": "Bad", "toTable": 123},
        {"fromTable": "Returns", "toTable": "   "},
        {"fromTable": "Refunds", "toTable": "\t"},
        {"fromTable": "A", "toTable": "Date"},
        {"fromTable": "B", "toTable": "date"},
    ]}
    assert role_playing_dimensions(model) == {"Date": ["A", "B"]}


def test_check_relationships_accepts_common_spellings():
    from aibi_toolkit.integrity import check_relationships

    model = {"relationships": [
        {"fromTable": "A", "toTable": "B", "crossFilterDirection": "Both"},
        {"fromTable": "C", "toTable": "D", "crossFilterDirection": "bothDirections"},
        {"fromTable": "E", "toTable": "F", "isActive": "false"},
        {"fromTable": "G", "toTable": "H", "isActive": False},
        {"fromTable": "I", "toTable": "J", "isActive": True, "crossFilterDirection": "one"},
        {"fromTable": "K", "toTable": "L", "isActive": "true"},
    ]}
    found = check_relationships(model)
    assert found["bidirectional"] == ["A -> B", "C -> D"]
    assert found["inactive"] == ["E -> F", "G -> H"]
