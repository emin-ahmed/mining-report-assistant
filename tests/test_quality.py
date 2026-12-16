from mra.chunk import Passage
from mra.quality import listed_tables, picture_tables


def P(table, text):
    return Passage("x-p0001-01", "x", "table", 14, "Mineral resource estimates", None, None, table, 1, 1, "1", text)


def test_table_whose_rows_are_a_picture_is_reported():
    """Guelb Moghrein pastes some tables in as images, so only the caption is text."""
    passages = [P("14-1", "Table 14-1  Mineralisation domains"),
                P("14-2", "Table 14-2  Statistics\nDomain   Mean   Max\n111      1.2    4.0\n112      1.1    3.9")]
    assert picture_tables(passages) == ["14-1"]


def test_a_table_split_over_passages_counts_once_and_as_readable():
    passages = [P("14-2", "Table 14-2  Statistics"), P("14-2", "Table 14-2  Statistics\nA   1   2\nB   3   4")]
    assert picture_tables(passages) == []


def test_tables_named_in_the_contents_are_listed_with_one_spelling():
    contents = ["LIST OF TABLES\nTable 14-1  Domains ........ 49\nTable 15.2 Reserves ........ 60\nTable 15—5 Shells ..... 61"]
    assert listed_tables(contents) == {"14-1", "15-2", "15-5"}
