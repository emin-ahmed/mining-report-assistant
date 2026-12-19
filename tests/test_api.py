import pytest
from fastapi.testclient import TestClient

import mra.api as api
from mra.catalog import Report
from mra.model import ModelError, OutOfCredit, Reply
from mra.page import Word
from mra.settings import Limits


def R(id, mine, country, date, **more):
    return Report(id, mine, country, "Operator", date, "100%", "https://example.com/x.pdf", 200, "0" * 64, **more)


REPORTS = [R("demo-2019", "Demo", "Mali", "2019-10-31"), R("demo-2024", "Demo", "Mali", "2024-12-31"),
           R("else-2020", "Else", "Ghana", "2020-01-01", basis="Figures are the owner's 90% share")]
CARD = {"id": "else-2020-p0012-01", "report": "else-2020", "mine": "Else", "country": "Ghana", "operator": "Operator", "effective_date": "2020-01-01",
        "kind": "table", "section": 15, "section_title": "Mineral reserve estimates", "subsection": None, "subsection_title": None,
        "table_printed": "15-3", "page": 12, "page_end": 13, "text": "Mineral Reserves\nTotal reserves   900 koz"}
SIZES = {"demo-2019": 300, "demo-2024": 500, "else-2020": 200}  # passages in each report
CLAIM = {"text": "Else has reserves of 900 koz.", "card": "C1", "quotes": ["Total reserves 900 koz"]}


class FakeWriter:
    name = "fake"

    def __init__(self, reply):
        self.reply = reply

    def ask(self, messages):
        if isinstance(self.reply, Exception):
            raise self.reply
        return Reply(self.reply, cost=0.001)


@pytest.fixture
def client(monkeypatch):
    """A server with a prepared search and a prepared model. `asked` keeps what the search received."""
    monkeypatch.setattr(api, "render", lambda pdf, page: b"\x89PNG")
    monkeypatch.setattr(api, "read_words", lambda pdf, page: [Word(0.1, 0.5, 0.2, 0.52, t) for t in ("Total", "reserves", "900", "koz")] if page == 13 else [])

    def start(reply={"answered": True, "claims": [CLAIM]}, cards=(CARD,), **more):
        asked = []

        def find(question, filters):
            asked.append((question, filters))
            if isinstance(cards, Exception):
                raise cards
            return list(cards)
        test = TestClient(api.create_app(find, lambda: FakeWriter(reply), REPORTS, SIZES, **more), base_url="http://localhost")
        test.asked = asked
        return test
    return start


def ask(client, question="What are the reserves at Else?", **filters):
    return client.post("/api/answers", json={"question": question} | filters)


def test_an_answer_gives_each_claim_with_its_source_and_where_it_is_printed(client):
    body = ask(client()).json()
    assert body["status"] == "answered" and body["language"] == "en"
    claim = body["claims"][0]
    assert claim["text"] == CLAIM["text"] and claim["quotes"] == CLAIM["quotes"]
    assert claim["note"] == "Figures are the owner's 90% share"
    assert {k: claim["source"][k] for k in ("report", "mine", "effective_date", "table", "page", "page_end")} == {
        "report": "else-2020", "mine": "Else", "effective_date": "2020-01-01", "table": "15-3", "page": 12, "page_end": 13}
    assert [(m["page"], m["quote"]) for m in claim["marks"]] == [(13, 0)]  # the table starts on page 12, the quoted row is on page 13
    assert claim["marks"][0]["x"] == pytest.approx(0.1) and claim["marks"][0]["width"] == pytest.approx(0.1)


def test_the_filters_reach_the_search(client):
    server = client()
    ask(server, "What are the reserves?", mine="Demo", country="Mali", year=2019)
    filters = server.asked[0][1]
    assert (filters.mine, filters.country, filters.year) == ("Demo", "Mali", 2019)


def test_a_refusal_has_no_claims_and_says_where_it_looked(client):
    body = ask(client({"answered": False, "claims": []})).json()
    assert body["status"] == "not found" and body["claims"] == []
    assert body["notes"] == ["I did not find this in the reports.", "Searched: Else (2020-01-01)."]


def test_an_answer_that_fails_the_checks_is_withheld_and_points_to_the_pages(client):
    body = ask(client({"answered": True, "claims": [CLAIM | {"text": "Else has reserves of 950 koz."}]})).json()
    assert body["status"] == "unchecked" and "950" not in str(body)
    assert body["look_at"][0]["page"] == 12


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_an_empty_or_endless_question_is_refused(client, question):
    server = client()
    assert ask(server, question).status_code == 422 and server.asked == []


def test_a_filter_that_matches_nothing_known_is_refused(client):
    assert ask(client(), mine="Atlantis").status_code == 422
    assert ask(client(), country="Atlantis").status_code == 422


@pytest.mark.parametrize("error, code", [(OutOfCredit("no credit left"), 503), (ModelError("cannot be reached"), 502)])
def test_a_problem_with_the_model_is_told_plainly(client, error, code):
    answer = ask(client(error))
    assert answer.status_code == code and str(error) in answer.json()["detail"]


def test_a_stopped_database_is_told_plainly(client):
    from qdrant_client.http.exceptions import ResponseHandlingException
    answer = ask(client(cards=ResponseHandlingException(ConnectionError("refused"))))
    assert answer.status_code == 503 and "docker compose up -d" in answer.json()["detail"]


def test_the_list_of_reports(client):
    rows = client().get("/api/reports").json()
    assert [r["id"] for r in rows] == ["demo-2019", "demo-2024", "else-2020"]
    assert [r["latest"] for r in rows] == [False, True, True]
    assert rows[0]["year"] == 2019 and rows[0]["pages"] == 200


def test_a_page_is_an_image(client):
    answer = client().get("/api/reports/else-2020/pages/12")
    assert answer.status_code == 200 and answer.headers["content-type"] == "image/png"


@pytest.mark.parametrize("path", ["else-2020/pages/0", "else-2020/pages/201", "nothing-2020/pages/1", "..%2F..%2F.env/pages/1"])
def test_a_page_outside_the_collection_is_not_served(client, path):
    assert client().get(f"/api/reports/{path}").status_code in (404, 422)


def test_another_website_cannot_use_the_server_under_its_own_name(client):
    assert client().get("/api/reports", headers={"host": "evil.example"}).status_code == 400


@pytest.mark.parametrize("question, filters, reports, passages", [
    ("What are the reserves at Else?", {}, ["else-2020"], 200),  # the question names a mine: only its report is searched
    ("How did the reserves of Demo change?", {}, ["demo-2019", "demo-2024"], 800),
    ("Which mines use solar power?", {}, ["demo-2024", "else-2020"], 700),  # every mine, in its newest report
    ("Which mines in Ghana use solar power?", {}, ["else-2020"], 200),
    ("Which mines use solar power?", {"year": 2019}, ["demo-2019"], 300),
    ("What are the reserves at Else?", {"mine": "Demo"}, [], 0),
])
def test_the_answer_says_truly_what_was_searched(client, question, filters, reports, passages):
    searched = ask(client({"answered": False, "claims": []}), question, **filters).json()["searched"]
    assert searched == {"reports": reports, "passages": passages, "all_reports": 3, "all_passages": 1000}


def test_over_the_limit_the_visitor_is_told_and_nothing_is_searched(client):
    server = client(limits=Limits(per_hour=1, per_day=None))
    assert ask(server).status_code == 200
    refused = ask(server)
    assert refused.status_code == 429 and "hour" in refused.json()["detail"] and len(server.asked) == 1


def test_a_question_that_is_not_valid_does_not_use_the_limit(client):
    server = client(limits=Limits(per_hour=1, per_day=None))
    ask(server, mine="Atlantis")
    assert ask(server).status_code == 200


def test_health_says_whether_the_database_answers(client):
    assert client().get("/api/health").json() == {"status": "ok"}
    def stopped():
        raise ConnectionError("refused")
    assert client(check_database=stopped).get("/api/health").status_code == 503


def test_the_public_name_must_be_declared(client):
    server = client(allowed_hosts=["localhost", "mines.example.com"])
    assert server.get("/api/reports", headers={"host": "mines.example.com"}).status_code == 200
    assert server.get("/api/reports", headers={"host": "evil.example"}).status_code == 400


def test_each_question_leaves_one_line_without_the_question_or_the_visitor(client, caplog):
    caplog.set_level("INFO", logger="mra")
    ask(client(), "What are the secret reserves at Else?")
    line = caplog.records[-1].getMessage()
    assert "answered" in line and "fake" in line and "secret" not in line and "testclient" not in line


def test_an_empty_database_is_told_plainly(client):
    from qdrant_client.http.exceptions import UnexpectedResponse
    answer = ask(client(cards=UnexpectedResponse(404, "Not Found", b"Collection `passages` doesn't exist!", None)))
    assert answer.status_code == 503 and "no passages yet" in answer.json()["detail"]
