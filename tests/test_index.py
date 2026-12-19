import json

import pytest

qdrant_client = pytest.importorskip("qdrant_client")

from mra.catalog import Report
from mra.index import COLLECTION, context, load
from mra.retrieve import find_cards, search
from mra.understand import Filters


def R(id, mine, date, **more):
    return Report(id, mine, "Mauritania", "Operator", date, "100%", "https://example.com/x.pdf", 1, "0" * 64, **more)


def P(report, n, text, section=15, table=None):
    return {"id": f"{report}-p{n:04d}-01", "report": report, "kind": "table" if table else "prose", "section": section,
            "section_title": "Mineral reserve estimates", "subsection": None, "subsection_title": None,
            "table": table, "page": n, "page_end": n, "printed_page": str(n), "text": text}


class FakeModel:
    """Stands in for the embedding model. Texts about gold point one way, all others the other way."""
    size = 2

    def __init__(self):
        self.embedded = []

    def passages(self, texts):
        self.embedded += texts
        return [[1.0, 0.1] if "gold" in t.lower() else [0.1, 1.0] for t in texts]

    def question(self, text):
        return [1.0, 0.1] if "gold" in text.lower() else [0.1, 1.0]


OLD, NEW, OTHER = R("demo-2019", "Demo", "2019-10-31"), R("demo-2024", "Demo", "2024-12-31"), R("else-2020", "Else", "2020-01-01")
REPORTS = [OLD, NEW, OTHER]


@pytest.fixture
def setup(tmp_path):
    def write(passages):
        for r in REPORTS:
            rows = [p for p in passages if p["report"] == r.id]
            (tmp_path / f"{r.id}.jsonl").write_text("".join(json.dumps(p) + "\n" for p in rows), encoding="utf-8")
    write([P("demo-2019", 1, "Reserves of gold 3,767 koz"), P("demo-2024", 1, "Reserves of gold 4,705 koz", table="15.1"),
           P("demo-2024", 2, "Water supply by pipeline"), P("else-2020", 1, "Reserves of gold 900 koz")])
    return qdrant_client.QdrantClient(":memory:"), FakeModel(), tmp_path, write


def test_loading_twice_creates_no_duplicates_and_embeds_nothing_new(setup):
    client, model, folder, _ = setup
    assert load(client, REPORTS, model, folder)["added"] == 4
    again = load(client, REPORTS, model, folder)
    assert (again["added"], again["unchanged"], again["removed"]) == (0, 4, 0)
    assert client.count(COLLECTION).count == 4 and len(model.embedded) == 4


def test_changed_passages_are_replaced_and_deleted_ones_removed(setup):
    client, model, folder, write = setup
    load(client, REPORTS, model, folder)
    write([P("demo-2019", 1, "Reserves of gold 3,767 koz"), P("demo-2024", 1, "Reserves of gold 9,999 koz")])
    result = load(client, REPORTS, model, folder)
    assert (result["added"], result["unchanged"], result["removed"]) == (1, 1, 2)
    assert client.count(COLLECTION).count == 2


def test_a_metadata_correction_updates_the_card_without_embedding_again(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    corrected = [OLD, NEW, R("else-2020", "Else", "2020-01-01", notes="Attributable share only.")]
    result = load(client, corrected, model, folder)
    assert result["relabelled"] == 1 and len(model.embedded) == 4
    assert search(client, model, "gold reserves", mine="Else")[0]["notes"] == "Attributable share only."


def test_the_embedded_text_names_the_mine_the_date_and_the_section():
    text = context(P("demo-2024", 1, "102,831 kt", table="15.1"), NEW)
    for word in ("Demo", "Mauritania", "2024", "Mineral reserve estimates", "102,831 kt"):
        assert word in text


def test_search_answers_from_the_newest_edition_unless_asked_otherwise(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    assert {h["report"] for h in search(client, model, "gold reserves", mine="Demo")} == {"demo-2024"}
    assert {h["report"] for h in search(client, model, "gold reserves", mine="Demo", all_editions=True)} == {"demo-2019", "demo-2024"}


def test_mine_is_a_strict_filter(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    assert {h["mine"] for h in search(client, model, "gold reserves", mine="Else")} == {"Else"}


def test_exact_number_is_found_through_the_keyword_half(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    assert search(client, model, "3767", all_editions=True)[0]["report"] == "demo-2019"


def test_a_comparison_gives_each_report_its_share(setup):
    client, model, folder, write = setup
    write([P("demo-2024", n, "gold reserves gold") for n in range(1, 9)] + [P("else-2020", 1, "Something about gold")])
    load(client, REPORTS, model, folder)
    hits = find_cards(client, model, "Compare the gold reserves of Demo and Else", REPORTS, limit=4)
    assert [h["report"] for h in hits] == ["demo-2024", "else-2020", "demo-2024", "demo-2024"]


def test_years_in_the_question_choose_the_editions(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    hits = find_cards(client, model, "How did gold reserves at Demo change between 2019 and 2024?", REPORTS)
    assert {h["report"] for h in hits} == {"demo-2019", "demo-2024"}


def test_the_expected_section_is_preferred_but_others_stay_possible(setup):
    client, model, folder, write = setup
    write([P("demo-2024", 1, "gold reserves reserves", section=6), P("demo-2024", 2, "gold reserves", section=15, table="15.1")])
    load(client, REPORTS, model, folder)
    hits = find_cards(client, model, "What are the gold reserves at Demo?", REPORTS)
    assert [h["section"] for h in hits] == [15, 6]


def test_a_year_filter_reaches_older_reports_without_naming_a_mine(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    assert {h["report"] for h in find_cards(client, model, "What are the gold reserves?", REPORTS, Filters(year=2019))} == {"demo-2019"}


def test_a_question_about_a_mine_outside_the_filters_finds_nothing(setup):
    client, model, folder, _ = setup
    load(client, REPORTS, model, folder)
    assert find_cards(client, model, "What are the gold reserves at Demo?", REPORTS, Filters(mine="Else")) == []


def test_the_statement_table_comes_first_for_a_resources_question(setup):
    """Seen live: for Essakane, the table of resources in stockpiles ranked 8th and the resource statement 11th,
    because the stockpile table repeats the word "resources" and is shorter. The standard says what a statement holds:
    measured, indicated and inferred figures. That table gets the first place."""
    client, model, folder, write = setup
    statement = ("Table 1-1: Demo Mineral Resource Statement\nCategory Tonnage Grade Au\nMeasured 20,981 0.64 429\n"
                 "Indicated 68,631 1.40 3,088\nInferred 8,521 1.47 402\nNotes: reported on a 100% basis, inclusive of reserves, "
                 "cut-off 0.5 g/t, pit shell at 1,900 per ounce, saprolite, transition and fresh rock, by an employee of the owner.")
    stockpiles = ("Table 1-2: Mineral Resources in Stockpiles\nMeasured 20,981 0.64 429\n"
                  "Notes: Mineral Resources in stockpiles, run-of-mine pad; Mineral Resources are reported in place.")
    write([P("demo-2024", 1, statement, section=1, table="1-1"), P("demo-2024", 2, stockpiles, section=1, table="1-2"),
           P("demo-2024", 3, "Mineral Resources are reported for the EMZ zone of the mine.", section=1)])
    load(client, REPORTS, model, folder)
    hits = find_cards(client, model, "What are the mineral resources of the Demo mine?", REPORTS, only="keywords")
    assert [h["page"] for h in hits][0] == 1 and {h["page"] for h in hits} == {1, 2, 3}


PAIR = R("pair-2024", "Gara-Yalea", "2024-12-31")


def test_the_statement_of_the_whole_mine_is_preferred_to_the_statement_of_one_part(setup):
    """Loulo-Gounkoto reports Loulo and Gounkoto apart, then together. The table of one part can match the words
    of the standard better, because it repeats them for each deposit. The whole mine's table must come first."""
    client, model, folder, write = setup
    reports = REPORTS + [PAIR]
    part = ("Table 15-22 Gara Mineral Reserves as of 31 December 2024\nProven 3.70 5.71 0.68\nProbable 12.18 5.63 2.20\n"
            "Proven + Probable 15.88 5.65 2.88\nProven 6.15 4.03 0.80\nProbable 7.39 4.01 0.95\nProven + Probable 13.54 4.02 1.75")
    whole = ("Table 15-1 Gara-Yalea Mineral Reserve Estimate Summary as of 31 December 2024\nCategory Tonnes Grade Gold\n"
             "Proven 13.84 4.07 1.81\nProbable 29.93 4.47 4.30\nProven and Probable 43.77 4.34 6.11\n"
             "Notes: reported on a 100% basis at a gold price of 1,300 per ounce, with dilution and ore loss, by the Qualified Person.")
    (folder / "pair-2024.jsonl").write_text(json.dumps(P("pair-2024", 1, part, table="15-22")) + "\n" + json.dumps(P("pair-2024", 2, whole, table="15-1")) + "\n", encoding="utf-8")
    load(client, reports, model, folder)
    hits = find_cards(client, model, "What are the reserves at Gara-Yalea?", reports, only="keywords")
    assert [h["page"] for h in hits] == [2, 1]


def test_a_new_server_starts_before_its_database_is_filled():
    from mra.retrieve import passages_per_report
    assert passages_per_report(qdrant_client.QdrantClient(":memory:")) == {}
