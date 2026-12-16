"""Split a parsed report into passages. Tables stay whole and keep their footnotes."""

import re
from collections import Counter
from dataclasses import asdict, dataclass

from .parse import DOT_LEADER, SECTION_NAMES, SectionStart

PROSE_WORDS = 240      # aim for passages of about this size
TABLE_WORDS = 600      # longer tables are split between rows
MIN_WORDS = 12

TABLE_NUMBER = r"^\s*Table\s+(\d{1,2}(?:[-.–—]\d{1,3}){0,2}[a-zA-Z]?)"
CAPTION = re.compile(TABLE_NUMBER + r"\s*[:.–-]?\s+(\S.*)$", re.I)
CAPTION_NUMBER_ALONE = re.compile(TABLE_NUMBER + r"\s*[:.–-]?\s*$", re.I)
CAPTION_IS_SENTENCE = re.compile(
    r"^(and|or|to|is|are|was|were|has|have|below|above|shows?|presents?|provides?|details?|lists?|gives?|"
    r"summari[sz]es|tabulates|following|notes?|contains?|outlines?|illustrates?|includes?|compares?|describes?|reports?|in|for|with)(?!\w)|^\([^)]*\)\.\s")
VERB = re.compile(r"\b(is|are|was|were|has|have|had|will|can|may)\b")
FIGURE = re.compile(r"^\s*(Figure|Plate|Photo)\s+\d", re.I)
SUBHEAD = re.compile(r"^\s{0,14}(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+([A-Z][^.]{2,100}|[A-Z].{2,100}[^.,;:])$")
NOTE_START = re.compile(r"^\s*(table\s+\S+\s+)?(notes?|sources?)\b", re.I)
NOTE_ITEM = re.compile(r"^\s*(\(?\d{1,2}[.)]|\(?[a-z][.)]|\*+|[•▪-])\s")
BACK_MATTER = re.compile(r"^\s*((28|29|30)(\.0)?\.?\s+[A-Z]|(CERTIFICATES?\b|DATE AND SIGNATURE))")


@dataclass
class Passage:
    id: str
    report: str
    kind: str  # "prose" or "table"
    section: int
    section_title: str
    subsection: str | None
    subsection_title: str | None
    table: str | None
    page: int  # PDF page
    page_end: int
    printed_page: str | None
    text: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Line:
    page: int
    text: str


def is_caption(line: str) -> bool:
    m = CAPTION.match(line)
    if not m or DOT_LEADER.search(line) or len(line.strip()) > 200:
        return False
    if line[m.end(1):].startswith(".") and VERB.search(m[2]):  # the number closed the previous sentence
        return False
    if line[m.end(1):].startswith(" ") and re.match(r"\d{1,2}\s+[a-z]", m[2]):  # "Table 16 4 presents"
        return False
    return not CAPTION_IS_SENTENCE.match(m[2])


def _columns(text: str) -> int:
    return len(re.split(r"\s{2,}", text.strip())) if text.strip() else 0


def _indent(text: str) -> int:
    return len(text) - len(text.lstrip())


def _is_prose(text: str) -> bool:
    return _columns(text) == 1 and len(text.strip()) >= 60


def _order(number: str) -> list[int]:
    return [int(n) for n in number.split(".")]


def _subheading(text: str, section: int, last: str | None) -> tuple[str, str] | None:
    """A numbered subheading of this section, in increasing order. Rejects table rows and grades."""
    m = SUBHEAD.match(text)
    if not m or _columns(re.sub(r"^\s*\S+\s+", "", text)) > 1:
        return None
    number = _order(m[1])
    if number[0] != section or (last and number <= _order(last)):
        return None
    before = _order(last) if last else [section, 0]
    if number[1] - before[1] > 5:  # a real subheading follows closely on the previous one
        return None
    return m[1], re.sub(r"\s+", " ", m[2]).strip()


def _margins(pages: list[list[str]]) -> dict[int, int]:
    """Left edge of body text on each page. Text to the right of it belongs to a table cell or a list."""
    prose = {p: [_indent(t) for t in lines if _is_prose(t)] for p, lines in enumerate(pages, 1)}
    usual = Counter(i for indents in prose.values() for i in indents).most_common(1)
    usual = usual[0][0] if usual else 0
    return {p: min([*indents, usual]) for p, indents in prose.items()}


def _table_end(lines: list[Line], start: int, section: int, sub: str | None, margins: dict[int, int]) -> int:
    """Index just past the table that begins at the caption on `start`, notes included."""
    in_notes, rows, blank = False, 0, False
    i = start + 1
    while i < len(lines):
        text = lines[i].text
        if not text.strip():
            blank, i = True, i + 1
            continue
        if is_caption(text) or FIGURE.match(text) or _subheading(text, section, sub):
            break
        if NOTE_START.match(text):
            in_notes = True
        elif in_notes:
            if blank and not NOTE_ITEM.match(text) and _indent(text) <= _indent(lines[start].text) and _is_prose(text):
                break
            if _is_prose(text) and not NOTE_ITEM.match(text) and _indent(text) == 0 and _indent(lines[i - 1].text) > 0:
                break
        elif _columns(text) >= 2:
            rows += 1
        elif _is_prose(text) and _indent(text) <= margins[lines[i].page] + 4 and (rows or i > start + 3):
            following = [l.text for l in lines[i + 1:i + 4] if l.text.strip()]
            if not (following and _columns(following[0]) >= 3):  # a long cell inside a row
                break
        blank, i = False, i + 1
    return i


def join_captions(pages: list[list[str]]) -> list[list[str]]:
    """Put a table's title back beside its number where a report prints them on two centred lines."""
    joined = []
    margins = _margins(pages)
    for p, lines in enumerate(pages, 1):
        out, i = [], 0
        while i < len(lines):
            line, j = lines[i], i + 1
            if CAPTION_NUMBER_ALONE.match(line) and _indent(line) > margins[p] + 8:  # not a wrapped sentence
                while j < len(lines) and not lines[j].strip():
                    j += 1
                title = lines[j] if j < len(lines) else ""
                if _columns(title) == 1 and len(title.strip()) <= 120 and not title.rstrip().endswith("."):
                    line, i = f"{line.rstrip()} {title.strip()}", j
            out.append(line)
            i += 1
        joined.append(out)
    return joined


def lift_captions(pages: list[list[str]]) -> list[list[str]]:
    """Move captions above their tables in a report that prints them below, so one rule fits all."""
    above = below = 0
    for lines in pages:
        filled = [l for l in lines if l.strip()]
        for i, line in enumerate(filled):
            if is_caption(line):
                before = sum(_columns(l) >= 2 for l in filled[max(0, i - 3):i]) >= 2
                after = sum(_columns(l) >= 2 for l in filled[i + 1:i + 6]) >= 2
                above += before and not after
                below += after and not before
    if above <= below:
        return pages
    lifted = []
    for lines in pages:
        out: list[str] = []
        floor = 0  # nothing above this line may be claimed by the next table
        for line in lines:
            if is_caption(line):
                top = len(out)
                while top > floor and not (_columns(out[top - 1]) == 1 and (
                        _is_prose(out[top - 1]) or out[top - 1].rstrip().endswith((".", ":")) or SUBHEAD.match(out[top - 1]))):
                    top -= 1
                out.insert(top, line)
                floor = len(out)
            else:
                out.append(line)
        lifted.append(out)
    return lifted


def _dedent(texts: list[str]) -> str:
    width = min((_indent(t) for t in texts if t.strip()), default=0)
    out = "\n".join(t[width:].rstrip() for t in texts)
    return re.sub(r"\n{3,}", "\n\n", out).strip("\n")


def _split_table(lines: list[Line]) -> list[list[Line]]:
    if sum(len(l.text.split()) for l in lines) <= TABLE_WORDS * 1.3:
        return [lines]
    filled = [l for l in lines if l.text.strip()]
    first_row = next((i for i, l in enumerate(filled[1:], 1) if i > 1 and len(re.findall(r"\d", l.text)) >= 2), 2)
    head = filled[:min(first_row, 7)]
    parts, current, words = [], [], 0
    for line in filled[len(head):]:
        current.append(line)
        words += len(line.text.split())
        if words >= TABLE_WORDS:
            parts.append(head + current)
            current, words = [], 0
    if current:
        parts.append(head + current)
    return parts


def _section_lines(pages: list[list[str]], sections: dict[int, SectionStart]):
    """Yield (section number, title, lines) in reading order."""
    starts = sorted(((s.page, s.line), n, s.title) for n, s in sections.items())
    flat = [(p, i, t) for p, lines in enumerate(pages, 1) for i, t in enumerate([*lines, ""])]
    for k, (begin, number, _) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else (len(pages) + 1, 0)
        lines = [Line(p, t) for p, i, t in flat if begin <= (p, i) < end][1:]
        back = []
        if number == 27:
            cut = next((i for i, l in enumerate(lines) if BACK_MATTER.match(l.text)), len(lines))
            lines, back = lines[:cut], lines[cut:]
        yield number, SECTION_NAMES[number], lines
        if back:
            yield 28, SECTION_NAMES[28], back


def chunk_report(report: str, pages: list[list[str]], sections: dict[int, SectionStart],
                 labels: list[str | None]) -> list[Passage]:
    passages: list[Passage] = []
    per_page: dict[int, int] = {}
    margins = _margins(pages)

    def add(kind: str, lines: list[Line], number: int, title: str, sub, table=None):
        filled = [l for l in lines if l.text.strip()]
        words = sum(len(l.text.split()) for l in filled)
        if not filled or (kind == "prose" and words < 3):
            return
        text = _dedent([l.text for l in (filled if kind == "table" else lines)])
        previous = passages[-1] if passages else None
        if (kind == "prose" and words < MIN_WORDS and previous and previous.kind == "prose"
                and previous.section == number and previous.subsection == (sub[0] if sub else None)):
            previous.text += "\n\n" + text
            previous.page_end = filled[-1].page
            return
        page = filled[0].page
        per_page[page] = per_page.get(page, 0) + 1
        passages.append(Passage(
            id=f"{report}-p{page:04d}-{per_page[page]:02d}", report=report, kind=kind, section=number,
            section_title=title, subsection=sub[0] if sub else None, subsection_title=sub[1] if sub else None,
            table=table, page=page, page_end=filled[-1].page, printed_page=labels[page - 1], text=text))

    for number, title, lines in _section_lines(pages, sections):
        sub, buffer, words, i = None, [], 0, 0

        def flush():
            nonlocal buffer, words
            add("prose", buffer, number, title, sub)
            buffer, words = [], 0

        while i < len(lines):
            text = lines[i].text
            if heading := _subheading(text, number, sub[0] if sub else None):
                flush()
                sub = heading
                i += 1
                continue
            if is_caption(text):
                flush()
                end = _table_end(lines, i, number, sub[0] if sub else None, margins)
                for part in _split_table(lines[i:end]):
                    add("table", part, number, title, sub, CAPTION.match(text)[1])
                i = end
                continue
            buffer.append(lines[i])
            words += len(text.split())
            at_break = not text.strip() or text.rstrip().endswith((".", ":", ";"))
            if (words >= PROSE_WORDS and at_break) or words >= PROSE_WORDS * 1.6:
                flush()
            i += 1
        flush()
    return passages


