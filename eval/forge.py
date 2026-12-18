"""Try to fool the citation checks: damage good claims on purpose, and count how many are refused. Uses no language model.

Reads the claims saved by `mra eval-answers` on the development questions. Run: uv run python eval/forge.py"""

import itertools
import json
import random
import re
from collections import Counter

from mra.catalog import DATA, load_reports
from mra.verify import ROW, _units, in_order, numbers, plain, problems

FIGURE = r"(?<![\w.,])\d(?:[\d,.]*\d)?"
rng = random.Random(7)
reports = load_reports()
label = {r.id: {"mine": r.mine, "effective_date": r.effective_date, "superseded_by": r.superseded_by} for r in reports}
cards = {}
for report in reports:
    with open(DATA / "passages" / f"{report.id}.jsonl", encoding="utf-8") as f:
        cards |= {p["id"]: p | label[report.id] for p in map(json.loads, f)}
claims = [c | {"card": cards[c["card"]]} for path in sorted((DATA / "answers").glob("development-*.json"))
          for row in json.loads(path.read_text(encoding="utf-8")) for c in row.get("claims", [])]


def one_digit(text: str) -> str:
    places = [m.start() for m in re.finditer(r"(?<![A-Za-z])\d", text)]
    if not places:
        return text
    i = rng.choice(places)
    return text[:i] + str((int(text[i]) + rng.randint(1, 8)) % 10) + text[i + 1:]


def swap(text: str, a: str, b: str) -> str:
    return re.sub(FIGURE, lambda m: {a: b, b: a}.get(m[0], m[0]), text)


def forgeries(c: dict):
    text, quotes, card = c["text"], c["quotes"], c["card"]
    yield "One digit changed in the sentence", one_digit(text), quotes, card
    yield "One digit changed in each quote", text, [one_digit(q) for q in quotes], card
    yield "Quote said to come from another report", text, quotes, rng.choice([o for o in cards.values() if o["report"] != card["report"]])
    yield "Another mine named", text.replace(card["mine"], rng.choice([r.mine for r in reports if r.mine != card["mine"] and not r.superseded_by])), quotes, card
    if "resource" not in text.lower():
        yield "Reserves called resources", re.sub("(?i)r[eé]serve", "resource", text), quotes, card
    elsewhere = sorted(numbers(card["text"]) - set().union(*map(numbers, quotes)))
    figures = [f for f in dict.fromkeys(re.findall(FIGURE, text)) if in_order(f)]
    if figures and elsewhere:
        yield "Real figure from elsewhere on the card", text.replace(rng.choice(figures), f"{rng.choice(elsewhere):f}", 1), quotes, card
    rows = [set(in_order(row)) for q in quotes for row in ROW.findall(plain(q))]
    units = _units(" ; ".join(quotes))
    for a, b in itertools.combinations(figures, 2):
        x, y = in_order(a)[0], in_order(b)[0]
        if any({x, y} <= row for row in rows):
            yield "Two figures of a table row swapped", swap(text, a, b), quotes, card
        elif x in units and y in units and not units[x] & units[y]:
            yield "Two figures of a sentence swapped, different units", swap(text, a, b), quotes, card
        else:
            yield "Two other figures swapped", swap(text, a, b), quotes, card


tried, refused = Counter(), Counter()
blocked = [c for c in claims if problems(c, c["card"], reports)]
for c in claims:
    for kind, text, quotes, card in forgeries(c):
        if (text, quotes, card) != (c["text"], c["quotes"], c["card"]):
            tried[kind] += 1
            refused[kind] += bool(problems({"text": text, "quotes": quotes}, card, reports))
print(f"good claims {len(claims)}, wrongly refused {len(blocked)}")
for c in blocked:
    print("  ", c["text"], problems(c, c["card"], reports))
for kind in tried:
    print(f"{kind:52} {refused[kind]:4} of {tried[kind]:4} refused")
