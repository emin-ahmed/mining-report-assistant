import pytest

from mra.answer import Answer
from mra.evaluate import grade, load_questions, summary, where_found

QUESTION = {"id": "q", "kind": "mines", "split": "development", "language": "en", "question": "?", "evidence": [
    {"report": "a-2024", "pages": [10, 18], "any_of": ["102,831"]},
    {"report": "b-2023", "pages": [5], "any_of": ["1,400/oz", "$1400"]}]}


def card(report, page, text, page_end=None):
    return {"report": report, "page": page, "page_end": page_end or page, "text": text}


def test_the_rank_of_the_first_right_page_is_found_for_each_piece_of_evidence():
    cards = [card("b-2023", 10, "102,831"), card("a-2024", 17, "x", page_end=18), card("b-2023", 5, "price US$1,400/oz")]
    assert where_found(QUESTION, cards) == {"page": [2, 3], "card": [None, 3]}


def test_a_figure_split_over_spaces_and_lines_still_counts():
    cards = [card("a-2024", 10, "total\n   102,831   kt"), card("b-2023", 5, "price  $1400")]
    assert where_found(QUESTION, cards)["card"] == [1, 2]


def test_a_question_passes_only_when_every_piece_of_evidence_is_in_the_top():
    found = [(QUESTION, {"page": [1, 9], "card": [1, 9]}), (QUESTION, {"page": [1, 8], "card": [1, None]})]
    result = summary(found, top=8)
    assert (result["all"]["questions"], result["all"]["page"], result["all"]["card"]) == (2, 1, 0)


def test_the_question_file_is_complete():
    questions = load_questions()
    assert len(questions) == 60 == len({q["id"] for q in questions})
    assert sum(q["split"] == "held-back" for q in questions) == 24
    assert all(bool(q["evidence"]) == (q["kind"] != "none") for q in questions)


def A(*claims, status="answered"):
    cards = [{"text": text, "card": {"report": report, "mine": report.split("-")[0].title()}} for text, report in claims]
    return Answer("q", status, claims=cards)


ASKED = {"kind": "mines", "language": "en", "evidence": [
    {"report": "demo-2024", "says": ["4,705", "koz"]}, {"report": "else-2020", "says": ["3.39|3,390"]}]}


def test_a_right_answer_says_every_expected_thing_from_the_right_report():
    assert grade(ASKED, A(("Demo has 4 705 koz", "demo-2024"), ("Else has 3,390 koz", "else-2020"))) == "right"


@pytest.mark.parametrize("claims", [
    [("Demo has 4,705 koz", "demo-2024")],  # one side missing
    [("Demo has 4,705 koz", "demo-2019"), ("Else has 3,390 koz", "else-2020")],  # right figure, wrong report
    [("Demo has 14,705 koz", "demo-2024"), ("Else has 3,390 koz", "else-2020")],  # a longer number
])
def test_a_wrong_or_partial_answer_is_not_right(claims):
    assert grade(ASKED, A(*claims)) == "incomplete"


def test_another_mine_is_a_grade_of_its_own():
    answer = A(("Demo has 4,705 koz", "demo-2024"), ("Else has 3,390 koz", "else-2020"), ("Third has 5 koz", "third-2020"))
    assert grade(ASKED, answer) == "wrong mine"


def test_saying_nothing_is_right_only_when_there_is_nothing():
    assert grade(ASKED, A(status="not found")) == "no answer"
    nothing = {"kind": "none", "language": "en", "evidence": []}
    assert grade(nothing, A(status="not found")) == "right"
    assert grade(nothing, A(("Demo has 4,705 koz", "demo-2024"))) == "should have refused"


def test_every_test_question_has_what_the_answer_must_say():
    assert all(e["says"] for q in load_questions() for e in q["evidence"])
