"""The web server: answers questions, lists the reports and draws their pages.

It is made of three addresses that return data. The page in web/ uses them, and so could any other program."""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from qdrant_client.http.exceptions import ResponseHandlingException

from .answer import Answer, Writer, answer, basis, claim_text, notes
from .catalog import ROOT, Report, latest_editions
from .model import ModelError, OutOfCredit
from .page import boxes, find_quote, read_words, render
from .retrieve import searched_reports
from .understand import Filters, is_french

WEB = ROOT / "web" / "dist"


class Question(BaseModel):
    question: str = Field(max_length=500)
    mine: str | None = None
    country: str | None = None
    year: int | None = None

    @field_validator("question")
    @classmethod
    def not_empty(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("write a question")
        return text.strip()


class Source(BaseModel):
    report: str
    mine: str
    effective_date: str
    table: str | None
    page: int
    page_end: int
    section: int
    section_title: str


class Mark(BaseModel):
    """Where quoted words are printed. Places are parts of the page, from 0 at the top left to 1."""
    quote: int  # which of the quotes, counting from 0
    page: int
    x: float
    y: float
    width: float
    height: float


class Claim(BaseModel):
    text: str
    quotes: list[str]
    note: str | None
    source: Source
    marks: list[Mark]


class Searched(BaseModel):
    """What was searched, out of everything there is."""
    reports: list[str]
    passages: int
    all_reports: int
    all_passages: int


class AnswerOut(BaseModel):
    status: Literal["answered", "not found", "unchecked"]
    language: Literal["en", "fr"]
    claims: list[Claim]
    notes: list[str]
    look_at: list[Source]  # when no claim passed the checks: the pages to read instead
    searched: Searched
    model: str
    seconds: float


class ReportOut(BaseModel):
    id: str
    mine: str
    country: str
    operator: str
    effective_date: str
    year: int
    pages: int
    url: str
    latest: bool
    superseded_by: str | None


def _source(card: dict) -> Source:
    return Source(table=card["table_printed"], **{k: card[k] for k in Source.model_fields if k != "table"})


def _marks(claim: dict, pdf: Path) -> list[Mark]:
    """A table can run over two pages, so each quote is looked for on all the pages of its card."""
    card, found = claim["card"], []
    for n, quote in enumerate(claim["quotes"]):
        for page in range(card["page"], card["page_end"] + 1):
            if words := find_quote(quote, read_words(pdf, page)):
                found += [Mark(quote=n, page=page, x=b.x0, y=b.y0, width=b.x1 - b.x0, height=b.y1 - b.y0) for b in boxes(words)]
                break
    return found


def _out(result: Answer, reports: list[Report], filters: Filters, sizes: dict[str, int]) -> AnswerOut:
    pdf, looked_in = {r.id: r.pdf for r in reports}, searched_reports(result.about, reports, filters)
    return AnswerOut(
        status=result.status, language="fr" if is_french(result.question) else "en", model=result.model, seconds=round(result.seconds, 1),
        claims=[Claim(text=claim_text(c, result.question), quotes=[" ".join(q.split()) for q in c["quotes"]], note=basis(c, reports),
                      source=_source(c["card"]), marks=_marks(c, pdf[c["card"]["report"]])) for c in result.claims],
        searched=Searched(reports=looked_in, passages=sum(sizes.get(r, 0) for r in looked_in), all_reports=len(reports), all_passages=sum(sizes.values())),
        notes=notes(result, reports), look_at=[_source(c) for c in result.cards[:3]] if result.status == "unchecked" else [])


def create_app(find: Callable[[str, Filters], list[dict]], writer: Callable[[], Writer], reports: list[Report], sizes: dict[str, int],
               web: Path = WEB) -> FastAPI:
    """`sizes` is the number of passages of each report."""
    app, by_id, latest = FastAPI(title="Mining report assistant"), {r.id: r for r in reports}, latest_editions(reports)
    # A web page elsewhere can point its own name at this computer. Only requests made to this computer by name are served.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.get("/api/reports")
    def list_reports() -> list[ReportOut]:
        return [ReportOut(year=int(r.effective_date[:4]), latest=r.id in latest,
                          **{k: getattr(r, k) for k in ReportOut.model_fields if k not in ("year", "latest")}) for r in reports]

    @app.post("/api/answers")
    def ask(asked: Question) -> AnswerOut:
        if asked.mine and asked.mine not in {r.mine for r in reports if not r.superseded_by}:
            raise HTTPException(422, f"There is no report on {asked.mine}.")
        if asked.country and asked.country not in {r.country for r in reports}:
            raise HTTPException(422, f"There is no report on a mine in {asked.country}.")
        filters = Filters(asked.mine, asked.country, asked.year)
        try:
            return _out(answer(asked.question, find(asked.question, filters), writer(), reports, filters), reports, filters, sizes)
        except OutOfCredit as error:
            raise HTTPException(503, str(error)) from error
        except ModelError as error:
            raise HTTPException(502, str(error)) from error
        except ResponseHandlingException as error:
            raise HTTPException(503, "The database does not answer. Start it with: docker compose up -d") from error

    @app.get("/api/reports/{report_id}/pages/{page}", response_class=Response)
    def page_image(report_id: str, page: int) -> Response:
        report = by_id.get(report_id)
        if not report or not 1 <= page <= report.pages:
            raise HTTPException(404, "There is no such page.")
        try:
            return Response(render(report.pdf, page), media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})
        except ValueError as error:
            raise HTTPException(404, f"{error}. Download the reports with: uv run mra fetch") from error

    if web.exists():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app
