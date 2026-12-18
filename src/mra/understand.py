"""Work out which mines, which editions and which sections a question is about. Plain rules, no model."""

import re
import unicodedata
from dataclasses import dataclass, field

from .catalog import Report, latest_editions

COUNTRIES = {"Ivory Coast": "Côte d'Ivoire", "Cote d'Ivoire": "Côte d'Ivoire", "DRC": "Democratic Republic of the Congo",
             "RDC": "Democratic Republic of the Congo", "Congo": "Democratic Republic of the Congo",
             "Mauritanie": "Mauritania", "Ethiopie": "Ethiopia", "Zambie": "Zambia"}
CHANGE = re.compile(r"\b(chang\w*|evol\w*|since|depuis|grow\w*|grew|increas\w*|decreas\w*|augment\w*|diminu\w*|"
                    r"previous|earlier|over time)\b")
# Words of a topic, in English and French, and the sections of NI 43-101 that cover it. Section 1 is the summary.
TOPICS = [
    (r"reserves?", [15, 1]),
    (r"resources?|ressources?", [14, 1]),
    (r"royalt\w*|redevance\w*|permits?|permis|licen[cs]\w*|owns?|ownership", [4, 22, 1]),
    (r"rain\w*|pleu\w*|pluie\w*|climat\w*|precipitation\w*", [5, 20]),
    (r"electric\w*|power|energy|energie|solar|solaire|grid|reseau|water|eaux?|roads?|routes?", [18, 5, 1]),
    (r"recover\w*|metallurg\w*|recuperation", [13, 17, 1]),
    (r"plants?|usine|process\w*|throughput|mill\w*", [17, 1]),
    (r"mining (?:method|rate|fleet|contractor)\w*|strip ratio|underground|blast\w*|pit|trucks?", [16, 1]),
    (r"costs?|cout\w*|opex|capex|aisc", [21, 22, 1]),
    (r"npv|irr|pay\w* back|payback|rembourse\w*|rate of return|van|tri", [22, 1]),
    (r"clos\w*|fermeture|environment\w*|communit\w*|villages?|tailings|residus|effluents?|wastewater|eaux usees", [20, 1]),
]


FRENCH = re.compile(r"\b(?:le|la|les|des|du|est|sont|quels?|quelles?|combien|comment|pourquoi|ou|une?|aux?|dans|avec|entre)\b")


@dataclass
class Understood:
    reports: list[str] = field(default_factory=list)  # empty: search every mine
    country: str | None = None
    sections: list[int] = field(default_factory=list)  # where the answer should be. A preference, never a filter
    left_out: list[str] = field(default_factory=list)  # mines or a country of the question that the filters exclude


@dataclass(frozen=True)
class Filters:
    """What the reader chose beside the question. Strict: nothing outside is ever searched."""
    mine: str | None = None
    country: str | None = None
    year: int | None = None  # of the effective date

    def allow(self, report: Report) -> bool:
        return (self.mine in (None, report.mine, report.superseded_by) and self.country in (None, report.country)
                and self.year in (None, int(report.effective_date[:4])))


def flat(text: str) -> str:
    """Lower case without accents, one character for each character of the original."""
    return "".join((unicodedata.normalize("NFKD", c)[0] if c != "’" else "'") for c in text).lower()


def is_french(text: str) -> bool:
    return bool(FRENCH.search(flat(text)))


def _names(reports: list[Report]) -> list[tuple[str, str]]:
    """Every name a mine goes by, longest first, so that Sabodala-Massawa is not read as Sabodala and Massawa."""
    names = {(flat(name), r.mine) for r in reports if not r.superseded_by for name in (r.mine, *r.aliases)}
    return sorted(names, key=lambda n: -len(n[0]))


def _mentions(text: str, reports: list[Report]) -> list[tuple[str, str]]:
    """The mines a text names, in order, each with the name that was used."""
    text, found = flat(text), {}
    covered = [False] * len(text)
    for name, mine in _names(reports):
        for m in re.finditer(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            if not any(covered[m.start():m.end()]):
                covered[m.start():m.end()] = [True] * (m.end() - m.start())
                found[m.start()] = (mine, name)
    return [mention for _, mention in sorted(found.items())]


def mines_named(text: str, reports: list[Report]) -> list[str]:
    return list(dict.fromkeys(mine for mine, _ in _mentions(text, reports)))


def understand(question: str, reports: list[Report], filters: Filters = Filters()) -> Understood:
    text = flat(question)
    years = {str(filters.year)} if filters.year else set(re.findall(r"\b(?:19|20)\d\d\b", text))
    mentions = _mentions(question, reports) or ([(filters.mine, flat(filters.mine))] if filters.mine else [])
    allowed = {r.id for r in reports if filters.allow(r)}
    chosen, left_out = [], []
    for mine, name in mentions:
        editions = [r for r in _editions(mine, name, years, bool(CHANGE.search(text)), reports) if r in allowed]
        chosen += [r for r in editions if r not in chosen]
        if not editions and mine not in left_out:
            left_out.append(mine)
    country = None
    if not mentions:
        places = {flat(r.country): r.country for r in reports} | {flat(k): v for k, v in COUNTRIES.items()}
        country = next((c for name, c in places.items() if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text)), None)
        if country and filters.country not in (None, country):
            left_out.append(country)
        country = filters.country or country
    sections = [n for words, numbers in TOPICS if re.search(rf"\b(?:{words})\b", text) for n in numbers]
    return Understood(chosen, country, list(dict.fromkeys(sections)), left_out)


def _editions(mine: str, name: str, years: set[str], change: bool, reports: list[Report]) -> list[str]:
    own = sorted((r for r in reports if r.mine == mine), key=lambda r: r.effective_date)
    older = [r for r in reports if r.superseded_by == mine and (flat(r.mine) == name or name == flat(mine))]
    dated = [r.id for r in sorted(own + older, key=lambda r: r.effective_date) if r.effective_date[:4] in years]
    newest = next(r.id for r in own if r.id in latest_editions(reports))
    if not dated:
        return [r.id for r in own] if change and not years else [newest]
    return dated + [newest] if change and len(dated) == 1 and newest not in dated else dated
