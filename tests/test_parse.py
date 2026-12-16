from mra.parse import clean_pages, find_sections, printed_label, toc_entries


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
