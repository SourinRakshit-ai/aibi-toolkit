from aibi_toolkit.tables import align_column, markdown_table


def test_markdown_table():
    out = markdown_table([{"name": "Total", "fmt": "#,0"}])
    assert out.splitlines()[0].startswith("| name")
    assert "---" in out


def test_align():
    rows = align_column([{"n": "a"}, {"n": "bbb"}], "n")
    assert rows[1]["n"] == "bbb"
    assert rows[0]["n"] == "a  "


def test_plain_table():
    from aibi_toolkit.tables import plain_table
    out = plain_table([{"a": "1"}])
    assert out.splitlines()[0] == "a"
    assert out.splitlines()[1] == "-"


def test_markdown_table_escapes_pipes_in_cells_and_headers():
    from aibi_toolkit.tables import markdown_table

    text = markdown_table([{"A|B": "C|D"}])
    lines = text.splitlines()
    assert lines[0] == "| A\\|B |"
    assert lines[2] == "| C\\|D |"
    assert len(lines[0].replace("\\|", "").split("|")) == 3


def test_markdown_table_renders_newlines_as_line_breaks():
    from aibi_toolkit.tables import markdown_table

    text = markdown_table([{"a": "x\ny", "b": "p\r\nq"}])
    lines = text.splitlines()
    assert len(lines) == 3
    assert "x<br>y" in lines[2] and "p<br>q" in lines[2]
