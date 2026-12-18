"""Find the passages that best match a question."""

from qdrant_client import QdrantClient, models

from .catalog import Report, latest_editions
from .index import COLLECTION, Model
from .keywords import question_vector
from .understand import Filters, Understood, understand

CANDIDATES = 50  # how many passages each ranking puts forward
STATEMENTS = {14, 15}  # resources and reserves: the standard requires these figures in a table


def find_cards(client: QdrantClient, model: Model, question: str, reports: list[Report], filters: Filters = Filters(),
               all_editions: bool = False, limit: int = 8, only: str | None = None) -> list[dict]:
    """The cards to answer from. Reads the mines, years and topic from the question, then gives each report an equal
    share of the places, so that in a comparison one mine cannot push the other out."""
    about = understand(question, reports, filters)
    chosen = about.reports
    if filters.mine and all_editions:
        chosen = [r.id for r in reports if filters.allow(r)]
    if not chosen:
        if about.left_out:
            return []
        return search(client, model, question, country=about.country, year=filters.year, all_editions=all_editions,
                      limit=limit, only=only, sections=about.sections)
    each = [search(client, model, question, report=r, limit=limit, only=only, sections=about.sections) for r in chosen]
    in_turn = [cards[place] for place in range(limit) for cards in each if place < len(cards)]
    return in_turn[:limit]


def searched_reports(about: Understood, reports: list[Report], filters: Filters = Filters()) -> list[str]:
    """The reports that find_cards looks in for this question."""
    if about.reports or about.left_out:
        return about.reports
    latest = latest_editions(reports)
    return [r.id for r in reports if about.country in (None, r.country) and (filters.allow(r) if filters.year else r.id in latest)]


def passages_per_report(client: QdrantClient) -> dict[str, int]:
    return {str(hit.value): hit.count for hit in client.facet(COLLECTION, key="report", limit=1000).hits}


def search(client: QdrantClient, model: Model, question: str, mine: str | None = None, country: str | None = None,
           report: str | None = None, all_editions: bool = False, limit: int = 8, only: str | None = None,
           sections: list[int] = (), year: int | None = None) -> list[dict]:
    """Rank the cards several ways and merge the rankings by position.

    Mine, country, year and edition are strict filters: a passage from the wrong mine is never returned. Sections are a
    preference: cards from them get an extra ranking, and the others stay in the running.
    `only` runs one half alone ("meaning" or "keywords"), to compare them."""
    keep = _must(mine=mine, country=country, report=report, year=year, latest=None if all_editions or report or year else True)
    indices, values = question_vector(question)
    halves = {"meaning": model.question(question), "keywords": models.SparseVector(indices=indices, values=values)}
    if only:
        halves = {only: halves[only]}
    filters = [keep]
    if sections:
        here = models.FieldCondition(key="section", match=models.MatchAny(any=list(sections)))
        filters.append(keep + [here])
        if STATEMENTS & set(sections):
            filters.append(keep + [here, *_must(kind="table")])
    found = client.query_points(
        COLLECTION, query=models.FusionQuery(fusion=models.Fusion.RRF), limit=limit,
        prefetch=[models.Prefetch(query=query, using=name, filter=models.Filter(must=f), limit=CANDIDATES)
                  for f in filters for name, query in halves.items()])
    return [p.payload | {"score": p.score} for p in found.points]


def _must(**fields) -> list[models.FieldCondition]:
    return [models.FieldCondition(key=k, match=models.MatchValue(value=v)) for k, v in fields.items() if v is not None]
