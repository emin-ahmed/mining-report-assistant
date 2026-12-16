from mra.chunk import chunk_report, is_caption
from mra.parse import SectionStart


def S(page, line, title):
    return SectionStart(page=page, line=line, title=title, confirmed=True)


RESERVES = [
    "15. MINERAL RESERVE ESTIMATE",
    "15.1  Statement",
    "Mineral Reserves for the demo mine are presented in the table below and were estimated",
    "by the Qualified Person using the mine planning block model described in Section 14.",
    "",
    "     Table 15-1: Demo Mineral Reserve Estimate",
    "        Deposit              Tonnage        Grade       Contained Gold",
    "     Classification            (kt)        (g/t Au)        (koz Au)",
    "         Proven              57,361          1.08            2,000",
    "    Combined Total          102,831          1.42            4,705",
    "Notes:",
    "    1.    CIM (2014) definitions were followed for Mineral Reserves.",
    "    2.    Mineral Reserves are estimated using an average long-term gold price of",
    "          US$1,600 per ounce.",
    "",
    "The reserve estimate includes all material inside the final pit design that can be mined",
    "and processed at a profit under the stated assumptions and parameters.",
]


def chunks(pages, sections, labels=None):
    return chunk_report("demo-2024", pages, sections, labels or [None] * len(pages))


def test_table_stays_whole_with_its_notes_and_layout():
    out = chunks([RESERVES], {15: S(1, 0, "MINERAL RESERVE ESTIMATE")})
    tables = [c for c in out if c.kind == "table"]
    assert len(tables) == 1
    t = tables[0]
    assert t.table == "15-1" and t.section == 15 and t.subsection == "15.1"
    assert "102,831          1.42            4,705" in t.text
    assert "US$1,600 per ounce" in t.text
    assert "final pit design" not in t.text
    assert "final pit design" in " ".join(c.text for c in out if c.kind == "prose")


def test_table_that_runs_onto_the_next_page_is_joined():
    p1 = ["16. MINING METHODS", "Table 16-1: Schedule", "Year     Ore (kt)     Grade (g/t)", "2025     8,000        1.20"]
    p2 = ["2026     8,100        1.30", "2027     8,200        1.40", "", "Mining is carried out with conventional trucks and shovels on ten metre benches at site."]
    t = [c for c in chunks([p1, p2], {16: S(1, 0, "MINING METHODS")}) if c.kind == "table"]
    assert len(t) == 1 and "8,200" in t[0].text
    assert (t[0].page, t[0].page_end) == (1, 2)


def test_sentence_starting_with_table_is_not_a_caption():
    assert is_caption("Table 25-1 Loulo-Gounkoto Risk Analysis")
    assert is_caption("   Table 15-1: Tasiast Mineral Reserve Estimate as at December 31, 2024")
    assert not is_caption("Table 25-1 details the Loulo-Gounkoto Risk Analysis as determined by the QPs.")
    assert not is_caption("Table 15-3 and Table 15-4. These were reviewed by the Qualified Person.")
    assert not is_caption("Table 15-1: Demo ............................. 160")


def test_long_table_is_split_and_every_part_repeats_the_caption_and_header():
    rows = [f"Row{i}     {i},000     1.{i:02d}     note" for i in range(400)]
    p = ["16. MINING METHODS", "Table 16-2: Long table", "Name     Tonnes     Grade     Remark", *rows]
    t = [c for c in chunks([p], {16: S(1, 0, "MINING METHODS")}) if c.kind == "table"]
    assert len(t) > 1
    assert all("Table 16-2: Long table" in c.text and "Tonnes     Grade" in c.text for c in t)
    assert all(any(r in c.text for c in t) for r in rows)


def test_prose_never_crosses_a_section_and_carries_its_page():
    a = "Costs were estimated from current contracts and recent site experience. " * 3
    b = "No economic analysis is required because the property is in production now. " * 3
    out = chunks([["21. CAPITAL AND OPERATING COSTS", a, "22. ECONOMIC ANALYSIS", b]],
                 {21: S(1, 0, "CAPITAL AND OPERATING COSTS"), 22: S(1, 2, "ECONOMIC ANALYSIS")}, ["217"])
    assert [c.section for c in out] == [21, 22]
    assert out[0].printed_page == "217" and out[0].page == 1


def test_ids_are_unique_and_stable():
    args = ([RESERVES], {15: S(1, 0, "MINERAL RESERVE ESTIMATE")})
    one, two = chunks(*args), chunks(*args)
    assert [c.id for c in one] == [c.id for c in two]
    assert len({c.id for c in one}) == len(one)


def test_decimal_numbers_in_text_do_not_become_subsections():
    p = ["15. MINERAL RESERVE ESTIMATE", "15.2  Dilution", "Grades averaged", "1.42 Grams per tonne over the year, which is in line with the plan and the model used."]
    out = chunks([p], {15: S(1, 0, "MINERAL RESERVE ESTIMATE")})
    assert {c.subsection for c in out} == {"15.2"}


def test_table_with_long_text_cells_is_not_cut_short():
    """Essakane 6-1 and Tasiast 21-3: a description column reads like prose but is indented."""
    p = ["6. HISTORY", "The project has been explored by several owners over the last forty years as listed below.", "",
         "                  Table 6-1:      Project History",
         "Year      Operator                  Work Completed",
         "                                    Artisanal mining; at peak, up to 15,000 artisanal miners worked at the zone",
         "1985",
         "                                    deposit",
         "                                    1:50,000 mapping of the zone, regional gold and base metals",
         "1986      Bureau des Mines          geochemical sampling, and evaluation of the surficial gold deposits",
         "",
         "Production from the heap leach plant was halted after three years because of low gold prices."]
    out = chunks([p], {6: S(1, 0, "HISTORY")})
    t = next(c for c in out if c.kind == "table")
    assert "15,000 artisanal miners" in t.text and "surficial gold deposits" in t.text
    assert "heap leach plant" not in t.text


def test_more_sentences_that_only_mention_a_table():
    assert not is_caption("Table 9-1 tabulates completed geophysical surveys since 2003.")
    assert not is_caption("Table 1-1 following illustrates the operating cost distribution business Area.")
    assert not is_caption("Table 16-5 (Mamba). The slope design may vary slightly at the lower levels of the pit")
    assert not is_caption("Table 4-11 notes: (1 to 19) corresponding coordinates associated with first grant")
    assert not is_caption("Table 13-2 note [1] Based on in-situ Mineral Resources as of 31 December 2025")


def test_notes_that_name_their_table_stay_with_it():
    p = ["4. PROPERTY DESCRIPTION", "Table 4-11: Permits", "Point     X          Y", "A         809 423    1 464 661",
         "Table 4-11 notes: (1 to 19) corresponding coordinates associated with first grant"]
    t = [c for c in chunks([p], {4: S(1, 0, "PROPERTY DESCRIPTION")}) if c.kind == "table"]
    assert len(t) == 1 and "associated with first grant" in t[0].text


def test_blank_lines_between_table_rows_are_removed():
    p = ["15. MINERAL RESERVES", "Table 15-23: Underground", "", "Deposit       Tonnes     Grade", "", "West 1        960        4.8", "", "TOTAL         3 767      4.3"]
    t = next(c for c in chunks([p], {15: S(1, 0, "MINERAL RESERVES")}) if c.kind == "table")
    assert "\n\n" not in t.text and "3 767" in t.text
