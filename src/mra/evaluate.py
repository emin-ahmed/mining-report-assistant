"""Score the search and the written answers against questions whose answers were checked in the PDFs."""

import re

import yaml

from .answer import Answer
from .catalog import ROOT
from .understand import flat
from .verify import numbers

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


def _says(expected: str, text: str) -> bool:
    """Is one of the accepted forms in the text? A figure is compared as a number, so that 4,705 is not found in 14,705."""
    return any(numbers(form) <= numbers(text) if form[0].isdigit() else form in flat(text) for form in expected.split("|"))


def _mine(report_id: str) -> str:
    return re.sub(r"-\d{4}(-\d\d)?$", "", report_id)


def grade(question: dict, answer: Answer) -> str:
    """"right", or what is wrong. The worst mistakes are an answer about the wrong mine, and an answer that no report gives."""
    if not question["evidence"]:
        return "should have refused" if answer.claims else "right"
    if not answer.claims:
        return "no answer"
    if {_mine(c["card"]["report"]) for c in answer.claims} - {_mine(e["report"]) for e in question["evidence"]}:
        return "wrong mine"
    for evidence in question["evidence"]:
        said = " ; ".join(c["text"] for c in answer.claims if c["card"]["report"] == evidence["report"])
        if not all(_says(expected, said) for expected in evidence["says"]):
            return "incomplete"
    return "right"
