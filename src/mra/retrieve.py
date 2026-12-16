"""Find the passages that best match a question."""

from qdrant_client import QdrantClient, models

from .index import COLLECTION, Model
from .keywords import question_vector

CANDIDATES = 50  # how many passages each half of the search puts forward


def _only(**fields) -> models.Filter:
    return models.Filter(must=[models.FieldCondition(key=k, match=models.MatchValue(value=v))
                               for k, v in fields.items() if v is not None])


def search(client: QdrantClient, model: Model, question: str, mine: str | None = None, country: str | None = None,
           report: str | None = None, all_editions: bool = False, limit: int = 8, only: str | None = None) -> list[dict]:
    """Search by meaning and by keywords, then merge the two rankings.

    Mine, country and edition are strict filters: a passage from the wrong mine is never returned.
    `only` runs one half alone ("meaning" or "keywords"), to compare them."""
    keep = _only(mine=mine, country=country, report=report, latest=None if all_editions or report else True)
    indices, values = question_vector(question)
    halves = {"meaning": model.question(question), "keywords": models.SparseVector(indices=indices, values=values)}
    if only:
        found = client.query_points(COLLECTION, query=halves[only], using=only, query_filter=keep, limit=limit)
    else:
        found = client.query_points(
            COLLECTION, query=models.FusionQuery(fusion=models.Fusion.RRF), limit=limit,
            prefetch=[models.Prefetch(query=q, using=name, filter=keep, limit=CANDIDATES) for name, q in halves.items()])
    return [p.payload | {"score": p.score} for p in found.points]
