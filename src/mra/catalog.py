"""The list of reports, read from reports.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


@dataclass(frozen=True)
class Report:
    id: str
    mine: str
    country: str
    operator: str
    effective_date: str
    ownership: str
    url: str
    pages: int
    sha256: str
    aliases: tuple[str, ...] = ()
    superseded_by: str | None = None  # the mine that now covers this one
    notes: str | None = None  # anything a reader of this report should know
    basis: str | None = None  # what share of the mine the figures stand for, when it is not all of it

    @property
    def pdf(self) -> Path:
        return DATA / "pdf" / f"{self.id}.pdf"


def load_reports(path: Path = ROOT / "reports.yaml") -> list[Report]:
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Report(**{**r, "effective_date": str(r["effective_date"]), "aliases": tuple(r.get("aliases", []))})
            for r in rows]


def latest_editions(reports: list[Report]) -> set[str]:
    """Report ids to answer from by default: the newest edition of every mine that still reports alone."""
    newest: dict[str, Report] = {}
    for r in reports:
        if not r.superseded_by and (r.mine not in newest or r.effective_date > newest[r.mine].effective_date):
            newest[r.mine] = r
    return {r.id for r in newest.values()}
