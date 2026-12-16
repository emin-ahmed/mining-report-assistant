"""Load passages into the Qdrant vector database."""

import hashlib
import json
import uuid
from pathlib import Path
from typing import Protocol

from qdrant_client import QdrantClient, models

from .catalog import DATA, Report, latest_editions
from .keywords import keyword_vector
from .quality import same_number

URL = "http://localhost:6333"
COLLECTION = "passages"
NAMESPACE = uuid.UUID("6f1c2f0e-3d0b-4a55-9a53-6d2f5f4c7a10")  # fixed, so a passage always gets the same point id
AVERAGE_LENGTH = 170.0  # words per passage, measured on 39 reports and fixed so that old and new cards stay comparable
BATCH = 64
FILTERS = {"report": "keyword", "mine": "keyword", "country": "keyword", "operator": "keyword", "kind": "keyword",
           "table": "keyword", "latest": "bool", "year": "integer", "section": "integer"}


class Model(Protocol):
    size: int
    def passages(self, texts: list[str]) -> list[list[float]]: ...
    def question(self, text: str) -> list[float]: ...


def point_id(passage_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, passage_id))


def context(passage: dict, report: Report) -> str:
    """The text that is embedded. A table of reserves rarely names its own mine, so the card says it."""
    place = f"{report.mine}, {report.country}. {report.operator}. Report effective {report.effective_date}."
    section = f"Section {passage['section']}: {passage['section_title']}."
    if passage["subsection"]:
        section += f" {passage['subsection']} {passage['subsection_title']}."
    return f"{place}\n{section}\n{passage['text']}"


def _payload(passage: dict, report: Report, latest: bool) -> dict:
    return passage | {
        "table": same_number(passage["table"]) if passage["table"] else None, "table_printed": passage["table"],
        "mine": report.mine, "country": report.country, "operator": report.operator, "ownership": report.ownership,
        "effective_date": report.effective_date, "year": int(report.effective_date[:4]), "latest": latest,
        "superseded_by": report.superseded_by, "notes": report.notes, "url": report.url}


def _hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def create(client: QdrantClient, size: int) -> None:
    if client.collection_exists(COLLECTION):
        return
    client.create_collection(
        COLLECTION,
        vectors_config={"meaning": models.VectorParams(size=size, distance=models.Distance.COSINE)},
        sparse_vectors_config={"keywords": models.SparseVectorParams(modifier=models.Modifier.IDF)})
    for field, kind in FILTERS.items():
        client.create_payload_index(COLLECTION, field, field_schema=kind)


def _stored(client: QdrantClient) -> dict[str, tuple[str, str]]:
    found, offset = {}, None
    while True:
        points, offset = client.scroll(COLLECTION, limit=2000, offset=offset, with_payload=["text_hash", "card_hash"])
        found |= {str(p.id): (p.payload["text_hash"], p.payload["card_hash"]) for p in points}
        if offset is None:
            return found


def load(client: QdrantClient, reports: list[Report], model: Model, folder: Path = DATA / "passages",
         progress=lambda done, total: None) -> dict:
    """Make the database match the passage files. Only new or changed text is embedded, which is the slow part."""
    create(client, model.size)
    stored, latest = _stored(client), latest_editions(reports)
    new, relabelled, wanted = [], 0, set()
    for report in reports:
        for line in (folder / f"{report.id}.jsonl").read_text(encoding="utf-8").splitlines():
            passage = json.loads(line)
            pid, text = point_id(passage["id"]), context(passage, report)
            payload = _payload(passage, report, report.id in latest)
            payload |= {"text_hash": _hash(text), "card_hash": _hash(payload)}
            wanted.add(pid)
            before = stored.get(pid)
            if before is None or before[0] != payload["text_hash"]:
                new.append((pid, text, payload))
            elif before[1] != payload["card_hash"]:
                client.overwrite_payload(COLLECTION, payload, points=[pid])
                relabelled += 1
    new.sort(key=lambda item: len(item[1]))  # texts of similar length share a batch, which wastes less of the card
    for start in range(0, len(new), BATCH):
        batch = new[start:start + BATCH]
        vectors = model.passages([text for _, text, _ in batch])
        client.upsert(COLLECTION, [models.PointStruct(id=pid, payload=payload, vector={
            "meaning": list(vector), "keywords": _sparse(*keyword_vector(text, AVERAGE_LENGTH))})
            for (pid, text, payload), vector in zip(batch, vectors)])
        progress(min(start + BATCH, len(new)), len(new))
    gone = [pid for pid in stored if pid not in wanted]
    if gone:
        client.delete(COLLECTION, points_selector=models.PointIdsList(points=gone))
    return {"added": len(new), "relabelled": relabelled, "removed": len(gone),
            "unchanged": len(wanted) - len(new) - relabelled, "total": client.count(COLLECTION).count}


def _sparse(indices: list[int], values: list[float]) -> models.SparseVector:
    return models.SparseVector(indices=indices, values=values)
