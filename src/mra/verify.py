"""Check each claim of the language model against the card it cites. Plain rules, no model.

A claim passes when its quotes are really on the card and every number in it is in those quotes. This proves the source,
not the reasoning: a true quote can still be described badly."""

import re
from decimal import Decimal

from .catalog import Report
from .understand import flat, mines_named

GROUPED = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?!\d)|(?<![\d.,])\d{1,3}(?: \d{3})+(?![\d])")
NUMBER = re.compile(r"(?<![a-z\d.,])\d+(?:[.,]\d+)?")
ROW = re.compile(r"\d[\d.,]*(?: \d[\d.,]*)+")  # figures with nothing between them: a row of a table
UNITS = {alias: names.split()[0] for names in (
    "% percent pourcent", "km kilometres kilometers", "m metres meters", "mm", "kv", "mw mwe", "oz ounces onces", "koz", "moz",
    "t tonnes", "kt", "mt", "mtpa mt/a", "g/t", "months mois month", "years ans year an", "days jours", "hours heures") for alias in names.split()}
WITH_UNIT = re.compile(rf"(?<![a-z\d.,])(\d+(?:[.,]\d+)?)[ -]?({'|'.join(sorted(map(re.escape, UNITS), key=len, reverse=True))})(?![\w/])")
WORDS = {w: Decimal(n) for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty".split())}
MONTHS = ["jan", "fe[bv]", "ma?r", "a[pv]r", "ma[iy]", "ju[ni]n", "ju[il]l", "au?[go]u", "sep", "oct", "nov", "dec"]
KINDS = {"reserves": re.compile(r"\breserves?\b"), "resources": re.compile(r"\bres+ources?\b")}


def plain(text: str) -> str:
    """The same text whatever its layout: one space between words, plain quote marks and dashes, no footnote marks."""
    text = re.sub(r"\^\d+", "", text)
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "-", text)
    text = re.sub(r"[‐‑‒–—−]", "-", text)
    return " ".join(re.sub("[“”]", '"', flat(text)).split())


def in_order(text: str) -> list[Decimal]:
    """The numbers in a text, read the same way whether it says 102,831 or 102 831, 1.42 or 1,42."""
    text = GROUPED.sub(lambda m: re.sub(r"[, ]", "", m[0]) if not m[0].startswith("0") else m[0], plain(text))
    return [Decimal(n.replace(",", ".")).normalize() for n in NUMBER.findall(text) if n != "000"]


def _units(text: str) -> dict[Decimal, set[str]]:
    """The units written right after each number."""
    text, found = GROUPED.sub(lambda m: re.sub(r"[, ]", "", m[0]), plain(text)), {}
    for number, unit in WITH_UNIT.findall(text):
        found.setdefault(Decimal(number.replace(",", ".")).normalize(), set()).add(UNITS[unit])
    return found


def numbers(text: str) -> set[Decimal]:
    return set(in_order(text))


def _swapped(text: str, quotes: list[str]) -> bool:
    """Are neighbours in a row of figures told the other way round? In a table, only the order says which is the tonnage."""
    told = in_order(text)
    for row in (in_order(m) for quote in quotes for m in ROW.findall(plain(quote))):
        here = [n for n in told if row.count(n) == 1]
        if any(0 < row.index(a) - row.index(b) <= 2 for a, b in zip(here, here[1:])):
            return True
    return False


def _quoted_numbers(quotes: list[str]) -> set[Decimal]:
    """Two columns of a table can look like one number with a space, so a quote is read both ways."""
    found = set()
    for quote in quotes:
        found |= numbers(quote) | numbers(re.sub(r"(?<=\d) (?=\d)", " ; ", plain(quote)))
        found |= {WORDS[w] for w in re.findall(r"[a-z]+", plain(quote)) if w in WORDS}
    return {n.normalize() for n in found}


def on_card(quote: str, text: str) -> bool:
    """Is the quote in the text, without cutting a word or a number at either end?"""
    quote, text = plain(quote), plain(text)
    start = text.find(quote)
    while quote and start >= 0:
        before, after = text[:start], text[start + len(quote):]
        cut = (re.search(r"\w$", before) and re.match(r"\w", quote) or re.search(r"\w$", quote) and re.match(r"\w", after)
               or re.search(r"\d[.,]$", before) and quote[0].isdigit() or re.match(r"[.,]\d", after) and quote[-1].isdigit())
        if not cut:
            return True
        start = text.find(quote, start + 1)
    return False


def _without_report_date(text: str, date: str) -> str:
    """Our code prints the date of the report next to each claim, so a claim may repeat it without a quote."""
    year, month, day = date.split("-")
    name = rf"{MONTHS[int(month) - 1]}\w*\.?"
    text = plain(text).replace(date, " ")
    text = re.sub(rf"\b0?{int(day)}(?:st|nd|rd|th|er)? {name},? {year}\b|\b{name} 0?{int(day)}(?:st|nd|rd|th)?,? {year}\b", " ", text)
    return re.sub(rf"\b{year}\b", " ", text)


def kinds(text: str) -> list[str]:
    """Reserves, resources or both, in the order they are named."""
    places = {kind: m.start() for kind, words in KINDS.items() if (m := words.search(plain(text)))}
    return sorted(places, key=places.get)


def _mixes_kinds(text: str, quotes: list[str], card: dict) -> str | None:
    """Resources are what is in the ground, reserves are the part worth mining. Confusing them is a serious error."""
    claimed, shown = kinds(text), kinds(" ".join(quotes))
    if not shown and card["kind"] == "table":
        shown = kinds("\n".join(card["text"].strip().splitlines()[:2]))[:1]
    if not shown and card["section"] in (14, 15):
        shown = ["resources" if card["section"] == 14 else "reserves"]
    return shown[0] if len(claimed) == len(shown) == 1 and claimed != shown else None


def parts_named(place: str, mine: str) -> list[str]:
    """Loulo-Gounkoto is two mines reported apart and together. The parts of the mine that a title or a quote gives
    reserves or resources for: "Loulo Mineral Reserves", but not "Loulo-Gounkoto Mineral Reserves", nor a company that
    carries the name of the mine, such as "Sabodala MC"."""
    parts = mine.split("-")
    if len(parts) < 2:
        return []
    return [part for part in parts if re.search(rf"(?<![-\w]){re.escape(flat(part))}(?: [a-z]+){{0,4}} (?:reserves?|res+ources?)\b", plain(place))]


def _only_part(text: str, quotes: list[str], card: dict) -> str | None:
    """The reserves of Loulo alone, given as those of Loulo-Gounkoto. A sentence that names the part is honest and passes."""
    if flat(card["mine"]) not in plain(text) or not kinds(text):
        return None
    for place in (" ".join(quotes), " ".join(card["text"].strip().splitlines()[:2])):
        if named := parts_named(place, card["mine"]):
            part = named[0] if len(named) == 1 else None
            if part and re.search(rf"(?<![-\w]){re.escape(flat(part))}(?![-\w])", plain(text)):
                return None
            return part
    return None


def problems(claim: dict, card: dict, reports: list[Report]) -> list[str]:
    """Everything wrong with a claim, in words the language model can act on. Empty if it passes."""
    quotes = [q for q in claim["quotes"] if q.strip()]
    if not quotes:
        return ["there is no quote"]
    found = [f'this quote is not on the card, word for word: "{q}"' for q in quotes if not on_card(q, card["text"])]
    if not re.search(r"[a-z]{3}", plain(" ".join(quotes))):
        found.append("the quote has only figures. Include the words on the same row or in the same sentence")
    if found:
        return found
    text = _without_report_date(claim["text"], card["effective_date"])
    known = _quoted_numbers(quotes)
    if missing := sorted(numbers(text) - known):
        found.append(f"these numbers are not in the quotes: {', '.join(_printed(n) for n in missing)}")
    elif _swapped(text, quotes):
        found.append("the figures are not in the same order as in the quote. Keep the order of the row, so that each figure keeps its own unit")
    printed = _units(" ; ".join(quotes))
    if changed := [n for n, units in _units(claim["text"]).items() if n in printed and not units & printed[n]]:
        found.append(f"these figures have another unit in the quote: {', '.join(_printed(n) for n in changed)}")
    if kind := _mixes_kinds(claim["text"], quotes, card):
        found.append(f"the card gives {kind}, and the claim calls them {'resources' if kind == 'reserves' else 'reserves'}")
    if part := _only_part(claim["text"], quotes, card):
        found.append(f"these figures are for only {part}, not for all of {card['mine']}. Name {part} in the sentence, or use a card with the total")
    own = {card["mine"], card.get("superseded_by")} | set(mines_named(" ".join(quotes), reports))
    if others := [m for m in mines_named(claim["text"], reports) if m not in own]:
        found.append(f"the card is about {card['mine']}, and the claim is about {', '.join(others)}")
    return found


def _printed(number: Decimal) -> str:
    return f"{number:f}" if 1900 <= number <= 2100 else f"{number:,f}"
