import pytest

from mra.answer import answer, as_text
from mra.catalog import Report
from mra.model import ModelError, Reply, read_reply
from mra.understand import Filters


def R(id, mine, date, **more):
    return Report(id, mine, "Mali", "Operator", date, "Owner 90%, State 10%", "https://example.com/x.pdf", 1, "0" * 64, **more)


REPORTS = [R("demo-2019", "Demo", "2019-10-31"), R("demo-2024", "Demo", "2024-12-31"),
           R("else-2020", "Else", "2020-01-01", basis="Figures are the owner's 90% share")]


def C(report, page, text, section=15, table=None):
    r = next(r for r in REPORTS if r.id == report)
    return {"id": f"{report}-p{page:04d}-01", "report": report, "mine": r.mine, "country": r.country, "operator": r.operator,
            "ownership": r.ownership, "effective_date": r.effective_date, "superseded_by": None, "kind": "table" if table else "prose",
            "section": section, "section_title": "Mineral reserve estimates", "subsection": None, "subsection_title": None,
            "table_printed": table, "page": page, "page_end": page, "text": text}


NEW = C("demo-2024", 169, "Mineral Reserves\nTotal reserves   102,831   4,705", table="15-1")
OLD = C("demo-2019", 150, "Mineral Reserves\nTotal reserves   120,838   7,207", table="15-2")
ELSE = C("else-2020", 12, "Mineral Reserves\nTotal reserves   900 koz", table="15-3")
GOOD = {"text": "Total reserves are 4,705 koz.", "card": "C1", "quotes": ["Total reserves 102,831 4,705"]}
BAD = {"text": "Total reserves are 5,000 koz.", "card": "C1", "quotes": ["Total reserves 102,831 5,000"]}


class FakeWriter:
    """Stands in for the language model: gives prepared replies and keeps what it was asked."""
    name = "fake"

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def ask(self, messages):
        self.asked.append([dict(m) for m in messages])
        answered, claims = self.replies.pop(0)
        return Reply({"answered": answered, "claims": claims}, cost=0.001)


def run(question, cards, *replies):
    writer = FakeWriter(*replies)
    return answer(question, cards, writer, REPORTS), writer


def test_a_checked_claim_is_returned_with_its_card():
    result, writer = run("What are the reserves at Demo?", [NEW], (True, [GOOD]))
    assert result.status == "answered" and len(writer.asked) == 1
    assert result.claims[0]["card"] is NEW and result.cost == pytest.approx(0.001)


def test_a_failed_claim_gets_one_retry_that_says_what_was_wrong():
    result, writer = run("What are the reserves at Demo?", [NEW], (True, [BAD]), (True, [GOOD]))
    assert result.status == "answered" and [c["text"] for c in result.claims] == [GOOD["text"]]
    assert "Total reserves 102,831 5,000" in writer.asked[1][-1]["content"]
    assert result.cost == pytest.approx(0.002)


def test_a_claim_that_fails_twice_is_removed_and_the_good_one_stays():
    result, writer = run("What are the reserves at Demo?", [NEW], (True, [GOOD, BAD]), (True, [BAD]))
    assert [c["text"] for c in result.claims] == [GOOD["text"]]
    assert len(result.removed) == 1 and len(writer.asked) == 2


def test_when_nothing_survives_the_answer_is_withheld():
    result, _ = run("What are the reserves at Demo?", [NEW], (True, [BAD]), (True, [BAD]))
    assert result.status == "unchecked" and result.claims == []
    assert "5,000" not in as_text(result, REPORTS) and "169" in as_text(result, REPORTS)


def test_a_card_that_was_not_given_is_rejected():
    result, _ = run("What are the reserves at Demo?", [NEW], (True, [GOOD | {"card": "C9"}]), (True, []))
    assert result.claims == []


def test_the_same_claim_is_not_shown_twice():
    result, _ = run("What are the reserves at Demo?", [NEW], (True, [GOOD, BAD]), (True, [GOOD]))
    assert len(result.claims) == 1


def test_no_answer_in_the_reports():
    result, writer = run("What is the salary of the director at Demo?", [NEW], (False, [GOOD]))
    assert result.status == "not found" and result.claims == [] and len(writer.asked) == 1
    text = as_text(result, REPORTS)
    assert "did not find" in text and "Demo" in text and "4,705" not in text


def test_no_cards_means_no_call():
    result, writer = run("What are the reserves at Demo?", [])
    assert result.status == "not found" and writer.asked == []


def test_the_model_is_told_when_no_known_mine_is_named():
    _, writer = run("What are the reserves at Syama?", [NEW, ELSE], (False, []))
    assert "names no mine" in writer.asked[0][-1]["content"]
    _, writer = run("What are the reserves at Demo?", [NEW], (True, [GOOD]))
    assert "names no mine" not in writer.asked[0][-1]["content"]


def test_the_model_sees_the_date_page_and_a_warning_on_old_figures():
    history = C("demo-2024", 40, "Historical reserves", section=6)
    _, writer = run("What are the reserves at Demo?", [NEW, history], (True, [GOOD]))
    sent = writer.asked[0][-1]["content"]
    assert "2024-12-31" in sent and "PDF page 169" in sent and "older figures" in sent


def test_a_side_of_a_comparison_without_a_claim_is_reported():
    result, _ = run("Compare the reserves of Demo and Else", [NEW, ELSE], (True, [GOOD]))
    assert result.nothing_for == ["else-2020"]
    assert "Nothing checked was found for Else" in as_text(result, REPORTS)


def test_the_text_gives_mine_date_table_page_quote_and_basis():
    claim = {"text": "Total reserves are 900 koz.", "card": "C1", "quotes": ["Total reserves 900 koz"]}
    result, _ = run("What are the reserves at Else?", [ELSE], (True, [claim]))
    text = as_text(result, REPORTS)
    for part in ("Else", "2020-01-01", "Table 15-3", "PDF page 12", "Total reserves 900 koz", "90% share"):
        assert part in text


def test_the_basis_is_only_given_for_reserves_and_resources():
    card = C("else-2020", 4, "The royalty rate is 4%.", section=4)
    claim = {"text": "Else pays a royalty of 4%.", "card": "C1", "quotes": ["The royalty rate is 4%."]}
    result, _ = run("What royalty does Else pay?", [card], (True, [claim]))
    assert "90% share" not in as_text(result, REPORTS)


def reply(content='{"answered": true, "claims": []}', **more):
    return {"choices": [{"message": {"content": content}, "finish_reason": "stop"} | more], "usage": {"cost": 0.002}, "provider": "P"}


def test_a_good_reply_is_read():
    assert read_reply(reply()) == Reply({"answered": True, "claims": []}, 0.002, "P")


@pytest.mark.parametrize("response", [
    {"error": {"code": 502, "message": "down"}},  # OpenRouter can report an error inside a successful reply
    reply(error={"message": "down"}), reply(finish_reason="length"), reply("not json"), reply('{"answered": true}'), reply(None),
])
def test_a_broken_reply_is_an_error_and_never_an_answer(response):
    with pytest.raises(ModelError):
        read_reply(response)


def test_the_owners_are_not_given_as_if_they_were_in_the_card():
    _, writer = run("What are the reserves at Demo?", [NEW], (True, [GOOD]))
    assert "Owner 90%" not in writer.asked[0][-1]["content"]


def test_a_french_answer_writes_numbers_the_french_way():
    claim = {"text": "Les réserves sont de 102,831 kt à 1.42 g/t.", "card": "C1", "quotes": ["Total reserves 102,831 1.42"]}
    card = NEW | {"text": "Mineral Reserves\nTotal reserves   102,831   1.42"}
    result, _ = run("Quelles sont les réserves de Demo ?", [card], (True, [claim]))
    text = as_text(result, REPORTS)
    assert "102 831 kt à 1,42 g/t" in text
    assert '"Total reserves 102,831 1.42"' in text  # the quote stays as printed


def test_an_english_answer_keeps_its_numbers():
    result, _ = run("What are the reserves at Demo?", [NEW], (True, [GOOD]))
    assert "4,705 koz" in as_text(result, REPORTS)


def test_a_french_question_gets_a_french_refusal():
    result, _ = run("Quel est le salaire du directeur de Demo ?", [NEW], (False, []))
    assert "Je n'ai pas trouvé" in as_text(result, REPORTS)


def test_the_first_failures_are_kept_for_our_logs():
    result, _ = run("What are the reserves at Demo?", [NEW], (True, [BAD]), (True, [GOOD]))
    assert result.first_failures[0]["text"] == BAD["text"]


def test_a_mine_left_out_by_the_filters_is_said_and_costs_nothing():
    writer = FakeWriter()
    result = answer("What are the reserves at Demo?", [], writer, REPORTS, Filters(mine="Else"))
    assert result.status == "not found" and writer.asked == []
    assert as_text(result, REPORTS) == "Nothing was searched, because your filters leave out Demo."


def test_a_chosen_mine_counts_as_named():
    writer = FakeWriter((False, []))
    result = answer("What are the reserves?", [NEW], writer, REPORTS, Filters(mine="Demo"))
    assert "names no mine" not in writer.asked[0][-1]["content"]
    assert "Searched: Demo (2024-12-31)." in as_text(result, REPORTS)


WHERE = C("demo-2024", 30, "Mineral Reserves are reported for the EMZ zone.", section=1)
POINTER = {"text": "Demo's reserves are reported for the EMZ zone.", "card": "C1", "quotes": ["Mineral Reserves are reported for the EMZ zone."]}


def test_for_a_question_about_figures_the_claims_from_tables_come_first():
    result, _ = run("What are the reserves at Demo?", [WHERE, NEW], (True, [POINTER, GOOD | {"card": "C2"}]))
    assert [c["card"]["page"] for c in result.claims] == [169, 30]


def test_other_questions_keep_the_order_of_the_model():
    plant = C("demo-2024", 60, "The plant treats 4,000 t/d.", section=17)
    power = C("demo-2024", 61, "Power plant   33 MW", section=18, table="18-1")
    first = {"text": "The plant at Demo treats 4,000 t/d.", "card": "C1", "quotes": ["The plant treats 4,000 t/d."]}
    second = {"text": "Demo has a 33 MW power plant.", "card": "C2", "quotes": ["Power plant 33 MW"]}
    result, _ = run("How is Demo powered?", [plant, power], (True, [first, second]))
    assert [c["card"]["page"] for c in result.claims] == [60, 61]
