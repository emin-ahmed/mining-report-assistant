"""Turn a technical report PDF into clean pages and locate its 27 standard sections."""

import html
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# NI 43-101 fixes the number and subject of every section. Companies vary the wording,
# so each pattern holds only the words that always appear at the start of the title.
SECTION_PATTERNS = {
    1: r"(executive\s+)?summary", 2: r"introduction", 3: r"reliance", 4: r"property",
    5: r"acces+[ia]b", 6: r"history", 7: r"geolog", 8: r"deposit\s+type", 9: r"exploration",
    10: r"drilling", 11: r"sampl", 12: r"data\s+verif", 13: r"mineral\s+process|metallurg",
    14: r"mineral\s+resource", 15: r"(mineral|ore)\s+reserve", 16: r"mining\s+me",
    17: r"recovery|process\s+plant", 18: r"(project\s+)?infrastructure", 19: r"market", 20: r"environment",
    21: r"(cap\w*al|cost)", 22: r"economic", 23: r"adjacent", 24: r"other\s+relevant",
    25: r"interpretation|conclusion", 26: r"recommend", 27: r"reference", 28: r"certificate|dates?\s+and\s+sign",
}
SECTION_NAMES = {
    1: "Summary", 2: "Introduction", 3: "Reliance on other experts",
    4: "Property description and location",
    5: "Accessibility, climate, local resources, infrastructure and physiography", 6: "History",
    7: "Geological setting and mineralization", 8: "Deposit types", 9: "Exploration",
    10: "Drilling", 11: "Sample preparation, analyses and security", 12: "Data verification",
    13: "Mineral processing and metallurgical testing", 14: "Mineral resource estimates",
    15: "Mineral reserve estimates", 16: "Mining methods", 17: "Recovery methods",
    18: "Project infrastructure", 19: "Market studies and contracts",
    20: "Environmental studies, permitting and social or community impact",
    21: "Capital and operating costs", 22: "Economic analysis", 23: "Adjacent properties",
    24: "Other relevant data and information", 25: "Interpretation and conclusions",
    26: "Recommendations", 27: "References", 28: "Dates, signatures and certificates",
}

HEADING = re.compile(r"^\s*(?:ITEM\s+)?(\d{1,2})(?:\.0)?\.?\s+([A-Za-z].*)$")
LABEL = re.compile(
    r"(?:^|\s{2,}|\|)\s*P\s?a\s?g\s?e\s*\|?\s*(\d{1,2}[-.]\d{1,3}|\d{1,4}|[ivxl]+)(?:\s*(?:of|\|)\s*\d+)?\s*$", re.I)
BARE_NUMBER = re.compile(r"(?:^|\s{2,})(\d{1,4})\s*$")
DOT_LEADER = re.compile(r"(?:[._]\s?){4,}")
PAGE_REF = r"(\d{1,2}[-.]\d{1,3}|\d{1,4})\s*$"
TOC_LINE = re.compile(
    r"^\s*(?:ITEM\s+)?(\d{1,2})(?:\.0)?\.?\s+([A-Z].*?)(?:\s*(?:[._]\s?){3,}\s*|\s+)" + PAGE_REF)
TOC_LINE_UNNUMBERED = re.compile(r"^(\s*)([A-Z][A-Za-z ,&]+?)\s*(?:\.\s?){3,}\s*" + PAGE_REF)
XML_TEXT = re.compile(r'<page number="(?P<page>\d+)"|<text top="(?P<top>-?\d+)" left="(?P<left>-?\d+)" '
                      r'width="(?P<width>-?\d+)" height="-?\d+" font="(?P<font>\d+)">(?P<text>.*?)</text>')
BROKEN_FONT = re.compile(r"[\x03-\x08\x0e-\x1f]")
CONTENTS_TITLE = re.compile(r"^\s*table of contents(\s*\(continued\))?\s*$", re.I)
FEW_SECTIONS = 14  # fewer numbered titles than this means the report's numbers were lost in the text


@dataclass(frozen=True)
class SectionStart:
    page: int  # PDF page, counting from 1
    line: int  # line on the cleaned page, counting from 0
    title: str
    confirmed: bool  # a second source (footer numbering or contents page) agrees


def extract_pages(pdf: Path) -> list[str]:
    """Text of each page with its visual layout kept, which is what keeps table columns aligned."""
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True)
    pages = [repair_text(p) for p in out.stdout.decode("utf-8", "replace").split("\f")[:-1]]
    sizes = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", str(pdf)], capture_output=True, check=True)
    return mark_raised(pages, raised_digits(sizes.stdout.decode("utf-8", "replace")))


def raised_digits(xml: str) -> list[tuple[int, str, str]]:
    """Footnote marks and exponents printed against a number, as (page, number, mark).

    Plain text loses the small print, so 14.47 with footnote 4 would read 14.474."""
    size = {m[1]: float(m[2]) for m in re.finditer(r'<fontspec id="(\d+)" size="([-\d.]+)"', xml)}
    found, page, before = [], 0, None
    for m in XML_TEXT.finditer(xml):
        if m["page"]:
            page, before = int(m["page"]), None
            continue
        text = html.unescape(re.sub(r"<[^>]+>", "", m["text"]))
        top, left, width, font = int(m["top"]), int(m["left"]), int(m["width"]), size.get(m["font"], 0)
        if before and re.fullmatch(r"\s*\d{1,2}\s*", text) and (number := re.search(r"\S*\d$", before["text"])):
            touching = abs(left - before["right"]) <= 3 and abs(top - before["top"]) < before["font"]
            if touching and font <= 0.8 * before["font"]:
                found.append((page, number[0], text.strip()))
        before = {"text": text, "right": left + width, "top": top, "font": font}
    return found


def mark_raised(pages: list[str], raised: list[tuple[int, str, str]]) -> list[str]:
    """Write a raised digit as ^4, the way people type it."""
    marked = list(pages)
    for page, number, mark in raised:
        joined = re.compile(rf"(?<![\w.,]){re.escape(number)}{mark}(?!\w)")
        marked[page - 1] = joined.sub(f"{number}^{mark}", marked[page - 1], count=1)
    return marked


def repair_text(text: str) -> str:
    """Undo a font fault that moves every character down by 29, so that 'TABLE' reads '7$%/('.

    The mark of a broken line is a control character, which the shift makes out of digits and spaces."""
    def fix(line: str) -> str:
        if not BROKEN_FONT.search(line):
            return line
        return "".join(chr(ord(c) + 29) if 3 <= ord(c) <= 97 and c != " " else c for c in line).rstrip()
    return "\n".join(fix(line) for line in text.split("\n"))


def _edge_lines(page: str) -> list[str]:
    """The lines where a page number can be: the last three, then the first four."""
    lines = [l for l in page.splitlines() if l.strip()]
    return [*reversed(lines[-3:]), *lines[:4]]


def printed_label(page: str) -> str | None:
    """The page number printed on the page itself, such as '161' or '15-1'."""
    return next((m[1] for line in _edge_lines(page) if (m := LABEL.search(line))), None)


def page_labels(pages: list[str]) -> list[str | None]:
    """The printed page number of every page. A number without the word 'Page' is trusted only
    when it counts up in step with the pages, because it could be any figure from a table."""
    labels = [printed_label(p) for p in pages]
    if sum(l is not None for l in labels) >= len(pages) / 2:
        return labels
    numbers = [{int(m[1]) for line in _edge_lines(p) if (m := BARE_NUMBER.search(line))} for p in pages]
    in_step = []
    for i, found in enumerate(numbers):  # the count can slip by a page, so compare with neighbours only
        near = Counter(j - n for j in range(max(0, i - 5), min(len(pages), i + 6)) for n in numbers[j])
        best = max(found, key=lambda n: near[i - n], default=None)
        in_step.append(str(best) if best is not None and near[i - best] >= 4 else None)
    if sum(n is not None for n in in_step) < len(pages) / 3:
        return labels
    return [label or number for label, number in zip(labels, in_step)]


def _shape(line: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", line.strip()))


def clean_pages(pages: list[str], top: int = 5, bottom: int = 2, share: float = 0.2) -> list[list[str]]:
    """Drop running headers and footers: lines at the page edge that recur across many pages."""
    split = [p.splitlines() for p in pages]

    def edges(lines: list[str]) -> set[int]:
        filled = [i for i, l in enumerate(lines) if l.strip()]
        return set(filled[:top]) | set(filled[-bottom:])

    counts = Counter()
    for lines in split:
        counts.update({_shape(lines[i]) for i in edges(lines)})
    limit = max(3, share * len(pages))
    running = {s for s, n in counts.items() if n >= limit}

    cleaned = []
    for lines in split:
        edge = edges(lines)
        cleaned.append([l.rstrip() for i, l in enumerate(lines)
                        if not (i in edge and (_shape(l) in running or LABEL.search(l)))])
    return cleaned


def blank_contents(pages: list[list[str]]) -> list[list[str]]:
    """Empty every contents page. They repeat headings and captions without saying anything new."""
    return [[] if any(CONTENTS_TITLE.match(l) for l in [l for l in lines if l.strip()][:4]) else lines
            for lines in pages]


def toc_entries(pages: list[str]) -> dict[int, int | str]:
    """Section number to printed page, read from the contents pages."""
    found = {}
    for page in pages:
        lines = page.splitlines()
        for line, following in zip(lines, [*lines[1:], ""]):
            if not TOC_LINE.match(line) and HEADING.match(line) and not HEADING.match(following):
                line = f"{line} {following.strip()}"  # a long title can wrap before its page number
            if (m := TOC_LINE.match(line)) and (number := _section_of(int(m[1]), m[2])):
                found.setdefault(number, _page_ref(m[3]))
    return found if len(found) >= FEW_SECTIONS else _unnumbered_toc(pages) | found


def _unnumbered_toc(pages: list[str]) -> dict[int, int | str]:
    """Contents lines without section numbers. Sections sit at the outermost indent, in order."""
    lines = [m for page in pages for line in page.splitlines() if (m := TOC_LINE_UNNUMBERED.match(line))]
    outermost = min((len(m[1]) for m in lines), default=0)
    found, number = {}, 0
    for m in lines:
        if len(m[1]) == outermost and (n := _section_by_title(m[2], after=number)):
            found[n] = _page_ref(m[3])
            number = n
    return found


def _page_ref(text: str) -> int | str:
    return int(text) if text.isdigit() else text


def _matches(number: int, title: str) -> bool:
    pattern = SECTION_PATTERNS.get(number)
    return bool(pattern and re.match(pattern, re.sub(r"\s+", " ", title.strip()), re.I))


def _section_of(number: int, title: str) -> int | None:
    """The standard section behind a numbered title. Some companies shift the closing sections,
    for example certificates at 27 and references at 28, so those are recognised by title."""
    if _matches(number, title):
        return number
    if 26 <= number <= 30:
        return next((n for n in (27, 28) if _matches(n, title)), None)
    return None


def _section_by_title(title: str, after: int = 0) -> int | None:
    return next((n for n in SECTION_PATTERNS if n > after and _matches(n, title)), None)


def _expected_pages(labels: list[str | None], toc: dict[int, int | str]) -> dict[int, int]:
    """Where each section should start, from numbering that is independent of the headings."""
    expected: dict[int, int] = {}
    offsets = Counter(i - int(l) for i, l in enumerate(labels, 1) if l and l.isdigit())
    offset = offsets.most_common(1)[0][0] if offsets else 0
    for number, printed in toc.items():
        guess = printed + offset if isinstance(printed, int) else 0
        printing = [i for i, l in enumerate(labels, 1) if l == str(printed)]
        if printing:
            expected[number] = min(printing, key=lambda i: abs(i - guess))
        elif isinstance(printed, int) and offsets:
            expected[number] = guess
    first: dict[int, int] = {}
    for i, label in enumerate(labels, 1):  # footers such as 15-1 name the section outright
        if label and (m := re.fullmatch(r"(\d{1,2})[-.](\d{1,3})", label)):
            first.setdefault(int(m[1]), i)
            if m[2] == "1":
                expected.setdefault(int(m[1]), i)
    return first | expected


def find_sections(pages: list[list[str]], labels: list[str | None], toc: dict[int, int | str]) -> dict[int, SectionStart]:
    """Locate each section by its heading, then check it against the report's own page numbering."""
    expected = _expected_pages(labels, toc)
    found = _place(_numbered_titles(pages), expected, labels, toc)
    if len(found) < FEW_SECTIONS:
        unnumbered = _place(_capital_titles(pages), expected, labels, toc)
        if len(unnumbered) > len(found):
            return unnumbered
    return found


Candidates = dict[int, list[tuple[int, int, str]]]  # section -> (page, line, title) of each possible heading


def _numbered_titles(pages: list[list[str]]) -> Candidates:
    candidates: Candidates = {}
    for p, lines in enumerate(pages, 1):
        for i, line in enumerate(lines):
            m = HEADING.match(line)
            if not m or DOT_LEADER.search(line) or re.search(r"\s" + PAGE_REF, line):  # a contents line
                continue
            title = re.sub(r"\s+", " ", m[2]).strip()
            if len(title) <= 110 and (number := _section_of(int(m[1]), title)):
                candidates.setdefault(number, []).append((p, i, title))
    return candidates


def _capital_titles(pages: list[list[str]]) -> Candidates:
    candidates: Candidates = {}
    for p, lines in enumerate(pages, 1):
        for i, line in enumerate(lines):
            title = re.sub(r"\s+", " ", line).strip()
            if title.isupper() and 6 <= len(title) <= 110 and not DOT_LEADER.search(line):
                if number := _section_by_title(title):
                    candidates.setdefault(number, []).append((p, i, title))
    return candidates


def _place(candidates: Candidates, expected: dict[int, int], labels: list[str | None],
           toc: dict[int, int | str]) -> dict[int, SectionStart]:
    """Pick one heading per section, in reading order. Sections 27 and 28 may come in either order."""
    found, after = {}, (0, -1)
    for number in sorted(candidates):
        later = [c for c in candidates[number] if (c[0], c[1]) > after]
        if not later:
            continue
        want = expected.get(number)
        page, line, title = min(later, key=lambda c: (abs(c[0] - want), c)) if want else later[0]
        printed = number in toc and labels[page - 1] == str(toc[number])
        found[number] = SectionStart(page, line, title, confirmed=want == page or printed)
        if number < 27:
            after = (page, line)
    return found


