"""Score the search against questions whose answers were checked in the PDFs."""

import yaml

from .catalog import ROOT

TOP = 8  # cards handed to the model that writes the answer


def load_questions(split: str | None = None) -> list[dict]:
    questions = yaml.safe_load((ROOT / "eval" / "questions.yaml").read_text(encoding="utf-8"))
    return [q for q in questions if split in (None, q["split"])]


def _plain(text: str) -> str:
    return " ".join(text.split()).lower()


def where_found(question: dict, cards: list[dict]) -> dict[str, list[int | None]]:
    """For each piece of evidence, the rank of the first card on a right page, and of the first that also holds the answer."""
    ranks = {"page": [], "card": []}
    for evidence in question["evidence"]:
        on_page = [rank for rank, c in enumerate(cards, 1) if c["report"] == evidence["report"]
                   and any(c["page"] <= page <= c["page_end"] for page in evidence["pages"])]
        holding = [rank for rank in on_page if any(_plain(t) in _plain(cards[rank - 1]["text"]) for t in evidence["any_of"])]
        ranks["page"].append(min(on_page, default=None))
        ranks["card"].append(min(holding, default=None))
    return ranks


def summary(found: list[tuple[dict, dict]], top: int = TOP) -> dict[str, dict[str, int]]:
    """Questions passed, in total and per group. A comparison passes only if every side of it was found."""
    result: dict[str, dict[str, int]] = {}
    for question, ranks in found:
        for group in ("all", question["kind"], question["language"]):
            row = result.setdefault(group, {"questions": 0, "page": 0, "card": 0})
            row["questions"] += 1
            for measure in ("page", "card"):
                row[measure] += all(rank is not None and rank <= top for rank in ranks[measure])
    return result
