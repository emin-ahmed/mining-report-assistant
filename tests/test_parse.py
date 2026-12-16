from mra.parse import (blank_contents, clean_pages, find_sections, mark_raised, page_labels, printed_label,
                       raised_digits, repair_text, toc_entries)


def page(*lines):
    return "\n".join(lines)


HEAD = "                         Demo Mine"


def test_printed_label_handles_the_three_footer_styles():
    assert printed_label("text\nMarch 2024                 Page 15-1") == "15-1"
    assert printed_label("text\n                       Page 161") == "161"
    assert printed_label("text\nEDV-TR01 |0                   Page | 738") == "738"
    assert printed_label("text\nno footer here") is None


def test_running_headers_and_footers_are_removed_but_content_stays():
    pages = [page(HEAD, f"Content number {w}", f"          Page {i}") for i, w in enumerate("abcdefghij", 1)]
    cleaned = clean_pages(pages)
    assert [[l.strip() for l in p if l.strip()] for p in cleaned][0] == ["Content number a"]
    assert all(len([l for l in p if l.strip()]) == 1 for p in cleaned)


def test_repeated_table_lines_in_page_middle_are_not_treated_as_headers():
    pages = [page(HEAD, "a1", "a2", "a3", "a4", "a5", "Total    10    20", "b1", "b2", "b3", "b4", f"   Page {i}") for i in range(1, 11)]
    assert all(any("Total" in l for l in p) for p in clean_pages(pages))


def test_toc_entries_reads_dotted_lines():
    toc = page("1.   SUMMARY ............................ 1", "15.  MINERAL RESERVE ESTIMATE ......... 160",
               "     15.1  Basis of Reserves .......... 162")
    assert toc_entries([toc]) == {1: 1, 15: 160}


def test_sections_found_when_two_start_on_the_same_page():
    """Sabodala-Massawa starts sections 22 and 23 halfway down one page."""
    body = [["21. CAPITAL AND OPERATING COSTS", "text"],
            ["more costs", "22.         ECONOMIC ANALYSIS", "text", "23.         ADJACENT PROPERTIES", "text"]]
    found = find_sections(body, labels=[None, None], toc={})
    assert (found[21].page, found[21].line) == (1, 0)
    assert (found[22].page, found[22].line) == (2, 1)
    assert (found[23].page, found[23].line) == (2, 3)


def test_contents_page_is_not_mistaken_for_the_section():
    """Fekola wraps long titles in its contents, leaving no page number on the line."""
    body = [["5.0  ACCESSIBILITY, CLIMATE, LOCAL RESOURCES, INFRASTRUCTURE, AND"],
            ["5.0  ACCESSIBILITY, CLIMATE, LOCAL RESOURCES, INFRASTRUCTURE, AND", "PHYSIOGRAPHY", "Real text."]]
    found = find_sections(body, labels=["xi", "5-1"], toc={})
    assert found[5].page == 2 and found[5].confirmed


def test_numbered_steps_and_table_rows_are_not_sections():
    body = [["1  CRUSHING", "2  MILLING", "15  Feasibility", "14   1.42   300"]]
    assert find_sections(body, labels=["348"], toc={}) == {}


def test_toc_page_confirms_heading_using_page_offset():
    body = [["front"], ["contents"], ["1. SUMMARY"], ["x"], ["2. INTRODUCTION"]]
    found = find_sections(body, labels=[None, None, "1", "2", "3"], toc={1: 1, 2: 3})
    assert found[2].page == 5 and found[2].confirmed


def test_heading_that_disagrees_with_the_contents_is_flagged():
    body = [["1. SUMMARY"], ["x"], ["2. INTRODUCTION"]]
    found = find_sections(body, labels=["1", "2", "3"], toc={1: 1, 2: 2})
    assert not found[2].confirmed


def test_toc_title_wrapped_over_two_lines_still_gives_its_page():
    toc = page("5.    ACCESSIBILITY, CLIMATE, LOCAL RESOURCES, INFRASTRUCTURE AND",
               "      PHYSIOGRAPHY ......................................... 29",
               "6.    HISTORY .............................................. 31")
    assert toc_entries([toc]) == {5: 29, 6: 31}


# Styles met when the collection grew from 5 reports to 39.

def test_printed_label_reads_page_numbers_in_the_header_and_other_wordings():
    assert printed_label("KALANA GOLD PROJECT            Page 14.6\ntext\nmore\nmore\nLycopodium") == "14.6"
    assert printed_label("text\nFINAL       5 July 2023       PAGE 50") == "50"
    assert printed_label("text\n                 Page 183 of 372") == "183"
    assert printed_label("text\n                 P a g e 64 | 126") == "64"
    assert printed_label("text\n                 P a g e | 187") == "187"


def test_sentence_that_ends_with_a_page_reference_is_not_a_label():
    assert printed_label("text\nThe full list of drill holes is given on page 12") is None


def test_bare_footer_numbers_become_labels_only_when_they_count_up_with_the_pages():
    pages = [page("text", f"31st August, 2022                  {i - 2}") if i > 2 else "cover" for i in range(1, 21)]
    pages[9] = page("text", "Total                  5000")
    labels = page_labels(pages)
    assert labels[2] == "1" and labels[19] == "18"
    assert labels[0] is None and labels[9] is None


def test_toc_reads_spaces_and_underscores_as_leaders():
    assert toc_entries([page("15.    MINERAL RESERVE ESTIMATES                     157")]) == {15: 157}
    assert toc_entries([page("2 INTRODUCTION ______________________ 38")]) == {2: 38}


def test_item_prefix_is_accepted():
    body = [["ITEM 14 MINERAL RESOURCE ESTIMATES", "text"], ["ITEM 15     MINERAL RESERVE ESTIMATE"]]
    found = find_sections(body, labels=[None, None], toc={})
    assert found[14].page == 1 and found[15].page == 2
    assert toc_entries([page("ITEM 6   HISTORY .............. 26")]) == {6: 26}


def test_misspelt_and_reworded_titles_are_recognised():
    body = [["5  ACCESSABILITY, CLIMATE, LOCAL"], ["16 MINING MEASQ ASQTHODS"], ["21 Cost Estimate"]]
    assert sorted(find_sections(body, labels=[None] * 3, toc={})) == [5, 16, 21]


def test_references_numbered_28_are_still_the_references():
    """Bibiani puts the certificates at 27 and the references at 28."""
    body = [["26. RECOMMENDATIONS"], ["27. CERTIFICATES OF QUALIFIED PERSONS"], ["28. REFERENCES"]]
    found = find_sections(body, labels=[None] * 3, toc={})
    assert (found[26].page, found[28].page, found[27].page) == (1, 2, 3)


def test_running_page_numbers_behind_a_section_number_confirm_the_section():
    """Assafou prints 15-323: section 15, page 323 of the whole report."""
    body = [["14. MINERAL RESOURCE ESTIMATES"], ["x"], ["15. MINERAL RESERVE ESTIMATES"], ["x"]]
    found = find_sections(body, labels=["14-320", "14-321", "15-322", "15-323"], toc={})
    assert found[15].page == 3 and found[15].confirmed


def test_contents_page_number_is_matched_to_the_page_that_prints_it():
    """Tasiast 2019 changes its page offset partway through."""
    body = [["1. SUMMARY"], ["insert"], ["2. INTRODUCTION"], ["x"], ["x"], ["x"]]
    found = find_sections(body, labels=["1", None, "2", "3", "4", "5"], toc={1: 1, 2: 2})
    assert found[1].confirmed and found[2].confirmed


def test_unnumbered_capital_titles_are_used_when_a_report_has_no_numbers():
    """Sanbrado loses its section numbers when the text is extracted."""
    body = [["  SUMMARY", "  Introduction"], ["  INTRODUCTION"], ["  RELIANCE ON OTHER EXPERTS"], ["  MINERAL RESERVE ESTIMATES"]]
    found = find_sections(body, labels=["1", "2", "3", "4"], toc={15: 4})
    assert {n: s.page for n, s in found.items()} == {1: 1, 2: 2, 3: 3, 15: 4}
    assert found[15].confirmed


def test_unnumbered_contents_are_read_from_the_outermost_indent():
    toc = page("      Executive Summary.................... 1", "                 Introduction ................. 2",
               "      Introduction .......................... 9", "      Mineral Reserve Estimates ......... 250")
    assert toc_entries([toc]) == {1: 1, 2: 9, 15: 250}


def test_bare_footer_numbers_may_shift_partway_through():
    """Séguéla inserts an unnumbered page, so the count slips by one."""
    pages = [page("text", f"Report R2020.002          {i if i <= 10 else i - 1}") for i in range(1, 31)]
    labels = page_labels(pages)
    assert labels[4] == "5" and labels[20] == "20"


def test_contents_line_with_a_single_space_before_the_page_number():
    """Yaouré prints 'HISTORY 34' in its contents."""
    body = [["6. HISTORY 34"], ["x"], ["6. History", "text"]]
    assert toc_entries([body[0][0]]) == {6: 34}
    assert find_sections(body, labels=[None] * 3, toc={})[6].page == 3


def test_contents_reference_beats_the_first_page_of_a_numbering_run():
    """Sabodala-Massawa 2021 numbers its front matter 1.1 to 1.26 before the summary starts at 1.27."""
    body = [["x"], ["x"], ["1.0 SUMMARY", "text"]]
    found = find_sections(body, labels=["1.1", "1.2", "1.3"], toc={1: "1.3"})
    assert found[1].page == 3 and found[1].confirmed


def test_heading_is_confirmed_when_its_own_page_prints_the_contents_number():
    """Tasiast 2019 prints page 29 twice."""
    labels = ["28", "29", "30", "31", "29", "30", "31", "32", "33"]
    body = [["x"], ["5. ACCESSIBILITY, CLIMATE"]] + [["x"]] * 7
    assert find_sections(body, labels, toc={5: 29})[5].confirmed


def test_process_plant_and_misspelt_capital_costs_are_recognised():
    body = [["17.0  PROCESS PLANT"], ["21. CAPTITAL OPERATING COSTS"]]
    assert sorted(find_sections(body, labels=[None] * 2, toc={})) == [17, 21]


def test_text_shifted_by_a_broken_font_is_repaired():
    """Massawa's total resource table and 16 Essakane 2020 tables come out with every letter moved by 29."""
    broken = "     7DEOH\x03\x14\x17\x10\x16\x1c\x030DVVDZD\x03*ROG   \x13\x11\x19\x1a\x1b\x03"
    assert repair_text(broken).split() == ["Table", "14-39", "Massawa", "Gold", "0.678"]
    assert repair_text(broken).startswith("     Table")


def test_normal_text_is_left_alone_by_the_repair():
    text = "TOTAL 102,831 kt at 1.42 g/t (100% basis)\n  ABC-12 & Côte d’Ivoire"
    assert repair_text(text) == text


def test_contents_pages_repeated_inside_the_report_are_blanked():
    """Sissingué repeats a contents page at the start of every section."""
    pages = [["1.0 SUMMARY", "text"], ["Table of Contents", "6.1 Introduction     6.1", "TABLES", "Table 6.2.1  Work   6.2"], ["6.0 HISTORY"]]
    assert blank_contents(pages) == [pages[0], [], pages[2]]


XML = """<page number="17" position="absolute" top="0" left="0" height="1188" width="918">
<fontspec id="1" size="15" family="Arial" color="#000000"/><fontspec id="2" size="9" family="Arial" color="#000000"/>
<text top="100" left="200" width="40" height="15" font="1">14.47</text>
<text top="96" left="240" width="5" height="9" font="2">4</text>
<text top="130" left="200" width="40" height="15" font="1">18.2</text>
<text top="130" left="300" width="5" height="9" font="2">7</text>
<text top="160" left="200" width="40" height="15" font="1">6.1</text>
<text top="160" left="240" width="9" height="15" font="1">5</text>
</page>"""


def test_small_digit_touching_a_number_is_recognised_as_raised():
    """Only the first pair counts: the second is far away, the third has the same size."""
    assert raised_digits(XML) == [(17, "14.47", "4")]


def test_raised_digits_are_marked_so_they_cannot_join_the_number():
    """Tasiast 2019 prints 14.47 with footnote 4, which plain text turns into 14.474."""
    pages = ["Cost   14.474   114.474", "Cost   14.474"]
    assert mark_raised(pages, [(1, "14.47", "4")]) == ["Cost   14.47^4   114.474", "Cost   14.474"]
