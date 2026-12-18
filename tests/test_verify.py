from decimal import Decimal as D

import pytest

from mra.catalog import Report
from mra.verify import numbers, problems

RESERVES = """Table 15-1:    Mineral Reserves statement for Tasiast, December 31, 2024
                         Tonnes     Grade    Gold
                          (kt)      (g/t)    (koz)
Proven                   40,391      0.97    1,254
Probable                 62,440      1.72    3,451
Proven and Probable     102,831     1.42^1   4,705
Notes: gold price of US$1,600/oz."""


def R(id, mine, date, **more):
    return Report(id, mine, "Mali", "Operator", date, "100%", "https://example.com/x.pdf", 1, "0" * 64, **more)


REPORTS = [R("tasiast-2024", "Tasiast", "2024-12-31"), R("fekola-2023", "Fekola", "2023-12-31", aliases=("Cardinal",)),
           R("new-2025", "Sabodala-Massawa", "2025-01-01", aliases=("Sabodala",)),
           R("sabodala-2017", "Sabodala", "2017-06-30", superseded_by="Sabodala-Massawa")]


def card(text=RESERVES, section=15, report="tasiast-2024", kind="table"):
    r = next(r for r in REPORTS if r.id == report)
    return {"text": text, "section": section, "report": r.id, "mine": r.mine, "effective_date": r.effective_date,
            "superseded_by": r.superseded_by, "kind": kind}


def check(claim, /, *quotes, **more):
    return problems({"text": claim, "quotes": list(quotes)}, card(**more), REPORTS)


TOTAL = "Proven and Probable 102,831 1.42 4,705"


@pytest.mark.parametrize("text, expected", [
    ("102,831 kt at 1.42 g/t", {D(102831), D("1.42")}),
    ("102 831 kt à 1,42 g/t", {D(102831), D("1.42")}),  # French
    ("US$1,600/oz", {D(1600)}),
    ("1.950 Moz", {D("1.95")}),
    ("14.47^4 Mt", {D("14.47")}),  # 4 is a footnote
    ("a P80 of 75 microns", {D(75)}),  # P80 is a name
    ("0,635 g/t", {D("0.635")}),
    ("120,838 (000's) tonnes", {D(120838)}),  # the unit, not a figure
    ("no figure", set()),
])
def test_numbers_are_read_however_they_are_written(text, expected):
    assert numbers(text) == expected


def test_a_claim_copied_from_the_card_passes():
    assert check("Proven and probable reserves are 102,831 kt at 1.42 g/t for 4,705 koz.", TOTAL) == []


def test_layout_spaces_line_breaks_and_quote_marks_do_not_matter():
    assert check("The mine is wholly-owned.", "the company’s wholly-owned  mine", kind="prose",
                 text="It is the company's wholly-\nowned\n mine today.") == []


def test_an_invented_quote_is_rejected():
    assert "quote" in check("Reserves are 5,000 koz.", "Proven and Probable 110,000 1.42 5,000")[0]


def test_a_number_that_is_not_in_the_quote_is_rejected():
    found = check("Reserves are 4,750 koz.", TOTAL)
    assert len(found) == 1 and "4,750" in found[0]


def test_a_number_from_another_row_is_rejected():
    assert check("Probable reserves are 4,705 koz.", "Probable 62,440 1.72 3,451")


def test_a_converted_number_is_rejected():
    assert check("Reserves are 4.705 Moz.", TOTAL)


def test_two_true_figures_may_not_be_swapped():
    assert "order" in check("Reserves are 4,705 kt at 1.42 g/t for 102,831 koz.", TOTAL)[0]


@pytest.mark.parametrize("claim, quote", [
    ("It treats 10.0 Mt/a of primary ore with 30% oxide.", "Primary plus 30% oxide Mt/a 10.0"),  # 30 is in the name of the row
    ("It gives 10.5% under Tier 1.", "Tier 1: 10.5% of all production"),
    ("Reserves are 48.9 Mt at 1.31 g/t for 2,068 koz, of which 7.2 Mt at 0.67 g/t for 155 koz are proven.",
     "Total Reserve 7.2 0.67 155 41.7 1.43 1,913 48.9 1.31 2,068"),  # the total first
])
def test_figures_may_be_told_in_another_order_when_they_keep_their_unit(claim, quote):
    assert check(claim, quote, text=quote) == []


LINE = "construction of 33 km of 225 kV line for 12 months"


def test_a_figure_keeps_its_unit():
    assert check("The line is 33 km long at 225 kV.", LINE, text=LINE, kind="prose") == []
    assert "unit" in check("The line is 225 km long at 33 kV.", LINE, text=LINE, kind="prose")[0]
    assert check("La ligne de 33 km est construite en 12 mois.", LINE, text=LINE, kind="prose") == []
    assert check("The line takes 12 years.", LINE, text=LINE, kind="prose")


def test_a_unit_that_is_only_in_the_column_title_is_not_judged():
    assert check("Reserves are 102,831 kt at 1.42 g/t.", TOTAL) == []


def test_a_quote_may_not_cut_a_number():
    assert check("Reserves are 705 koz.", "Proven and Probable 102,831 1.42 4,70")
    assert check("Reserves are 831 kt.", "831 1.42 4,705")


def test_a_quote_needs_words_not_only_figures():
    assert check("Reserves are 4,705 koz.", "4,705")


def test_a_claim_needs_a_quote():
    assert check("Reserves are large.")
    assert check("Reserves are large.", "  ")


def test_several_quotes_support_one_claim():
    assert check("Reserves are 4,705 koz at a gold price of US$1,600/oz.", TOTAL, "gold price of US$1,600/oz") == []


def test_the_date_of_the_report_needs_no_quote():
    assert check("At 31 December 2024, reserves were 4,705 koz.", TOTAL) == []
    assert check("Au 31 décembre 2024, les réserves étaient de 4 705 koz.", TOTAL) == []
    assert check("The report effective 2024-12-31 gives reserves of 4,705 koz.", TOTAL) == []
    assert check("The report effective 2023-12-31 gives reserves of 4,705 koz.", TOTAL)
    assert check("In 2023, reserves were 4,705 koz.", TOTAL)


def test_a_date_that_is_not_in_the_quote_is_named_as_it_is_written():
    assert "2018" in check("At 31 December 2018, reserves were 4,705 koz.", TOTAL)[0]


def test_a_number_written_as_a_word_in_the_report():
    assert check("There are 20 generators.", "twenty generators", text="It has twenty generators.", kind="prose") == []


def test_reserves_and_resources_are_not_confused():
    resources = "Table 14-1: Mineral Resources, exclusive of Mineral Reserves\nIndicated   50,000   1.1   1,800"
    row = "Indicated 50,000 1.1 1,800"
    assert check("Indicated resources are 1,800 koz.", row, text=resources, section=14) == []
    assert "resources" in check("Reserves are 1,800 koz.", row, text=resources, section=14)[0]
    assert "reserves" in check("Les ressources sont de 4 705 koz.", TOTAL)[0]


def test_a_claim_about_another_mine_is_rejected():
    assert "Fekola" in check("Fekola has 4,705 koz of reserves.", TOTAL)[0]
    assert "Fekola" in check("Cardinal has 4,705 koz of reserves.", TOTAL)[0]


def test_a_mine_named_in_the_quote_or_replaced_by_another_is_accepted():
    assert check("The plant is like the one at Fekola.", "similar to Fekola", text="It is similar to Fekola.", kind="prose") == []
    assert check("Sabodala has a plant.", "has a plant", text="It has a plant.", kind="prose", report="sabodala-2017") == []


HALF = """Table 15-22 Sabodala Mineral Reserves as of 31 December 2024
                       Tonnes   Grade   Gold
Proven + Probable      43.77    4.34    6.11"""
HALF_ROW = "Proven + Probable 43.77 4.34 6.11"


def test_a_table_of_one_part_is_not_given_as_the_whole_mine():
    """Seen in a real answer: the reserves of Loulo alone, given as those of Loulo-Gounkoto."""
    whole = "Sabodala-Massawa's reserves are 43.77 Mt at 4.34 g/t for 6.11 Moz"
    title = "Table 15-22 Sabodala Mineral Reserves as of 31 December 2024"
    for quotes in ([title, HALF_ROW], [HALF_ROW]):  # with or without the title among the quotes
        assert "only Sabodala" in check(whole, *quotes, text=HALF, report="new-2025")[0]
    part = "Sabodala's reserves, one part of the mine, are 43.77 Mt at 4.34 g/t for 6.11 Moz"
    assert check(part, title, HALF_ROW, text=HALF, report="new-2025") == []


def test_a_table_of_the_whole_mine_or_of_both_parts_is_accepted():
    claim = "Sabodala-Massawa's reserves are 43.77 Mt at 4.34 g/t for 6.11 Moz"
    for name in ("Sabodala-Massawa", "Sabodala and Massawa", "Combined"):
        text = HALF.replace("Sabodala", name)
        assert check(claim, HALF_ROW, text=text, report="new-2025") == []


def test_the_name_of_a_company_is_not_a_part_of_the_mine():
    text = HALF.replace("Table 15-22 Sabodala", "Table 15-1").replace("Proven + Probable", "Total Sabodala MC (90% owned)")
    assert check("Sabodala-Massawa's reserves are 43.77 Mt at 4.34 g/t for 6.11 Moz", "Total Sabodala MC (90% owned) 43.77 4.34 6.11",
                 text=text, report="new-2025") == []


def test_a_sentence_that_names_the_part_as_well_as_the_whole_mine_is_accepted():
    """What the correction asks for: name the part. "Sabodala, one part of Sabodala-Massawa, has..." is honest."""
    both = "Sabodala, one part of Sabodala-Massawa, has reserves of 43.77 Mt at 4.34 g/t for 6.11 Moz"
    assert check(both, "Table 15-22 Sabodala Mineral Reserves as of 31 December 2024", HALF_ROW, text=HALF, report="new-2025") == []
