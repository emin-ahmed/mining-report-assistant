"""Turn a technical report PDF into clean pages and locate its 27 standard sections."""

import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# NI 43-101 fixes the number and subject of every section. Companies vary the wording,
# so each pattern holds only the words that always appear at the start of the title.
SECTION_PATTERNS = {
    1: r"(executive\s+)?summary", 2: r"introduction", 3: r"reliance", 4: r"property",
    5: r"accessib", 6: r"history", 7: r"geolog", 8: r"deposit\s+type", 9: r"exploration",
    10: r"drilling", 11: r"sampl", 12: r"data\s+verif", 13: r"mineral\s+process|metallurg",
    14: r"mineral\s+resource", 15: r"(mineral|ore)\s+reserve", 16: r"mining\s+method",
    17: r"recovery", 18: r"(project\s+)?infrastructure", 19: r"market", 20: r"environment",
    21: r"capital", 22: r"economic", 23: r"adjacent", 24: r"other\s+relevant",
    25: r"interpretation|conclusion", 26: r"recommend", 27: r"reference",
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

HEADING = re.compile(r"^\s*(\d{1,2})(?:\.0)?\.?\s+([A-Za-z].*)$")
LABEL = re.compile(r"Page\s*\|?\s*(\d{1,2}-\d{1,3}|\d{1,4}|[ivxl]+)\s*$")
DOT_LEADER = re.compile(r"(?:\.\s?){4,}")
TOC_LINE = re.compile(r"^\s*(\d{1,2})(?:\.0)?\.?\s+([A-Z].*?)\s*(?:\.\s?){3,}\s*(\d{1,2}-\d{1,3}|\d{1,4})\s*$")


@dataclass(frozen=True)
class SectionStart:
    page: int  # PDF page, counting from 1
    line: int  # line on the cleaned page, counting from 0
    title: str
    confirmed: bool  # a second source (footer numbering or contents page) agrees


def extract_pages(pdf: Path) -> list[str]:
    """Text of each page with its visual layout kept, which is what keeps table columns aligned."""
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8", "replace").split("\f")[:-1]


def printed_label(page: str) -> str | None:
    """The page number printed on the page itself, such as '161' or '15-1'."""
    lines = [l for l in page.splitlines() if l.strip()]
    for line in reversed(lines[-3:]):
        if m := LABEL.search(line):
            return m[1]
    return None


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


def toc_entries(pages: list[str]) -> dict[int, int | str]:
    """Section number to printed page, read from the contents pages."""
    found = {}
    for page in pages:
        lines = page.splitlines()
        for line, following in zip(lines, [*lines[1:], ""]):
            if not DOT_LEADER.search(line) and HEADING.match(line) and not HEADING.match(following):
                line = f"{line} {following.strip()}"  # a long title can wrap before its page number
            if (m := TOC_LINE.match(line)) and _is_title(int(m[1]), m[2]):
                found.setdefault(int(m[1]), int(m[3]) if m[3].isdigit() else m[3])
    return found


def _is_title(number: int, title: str) -> bool:
    pattern = SECTION_PATTERNS.get(number)
    return bool(pattern and re.match(pattern, re.sub(r"\s+", " ", title.strip()), re.I))


def _expected_pages(labels: list[str | None], toc: dict[int, int | str]) -> dict[int, int]:
    """Where each section should start, from numbering that is independent of the headings."""
    expected = {}
    for i, label in enumerate(labels, 1):  # footers such as 15-1 name the section outright
        if label and (m := re.fullmatch(r"(\d{1,2})-1", label)):
            expected.setdefault(int(m[1]), i)
    offsets = Counter(i - int(l) for i, l in enumerate(labels, 1) if l and l.isdigit())
    if offsets:
        offset = offsets.most_common(1)[0][0]
        for number, printed in toc.items():
            if isinstance(printed, int):
                expected.setdefault(number, printed + offset)
    return expected


def find_sections(pages: list[list[str]], labels: list[str | None], toc: dict[int, int | str]) -> dict[int, SectionStart]:
    """Locate each section by its heading, then check it against the report's own page numbering."""
    expected = _expected_pages(labels, toc)
    candidates: dict[int, list[tuple[int, int, str]]] = {}
    for p, lines in enumerate(pages, 1):
        for i, line in enumerate(lines):
            m = HEADING.match(line)
            if not m or DOT_LEADER.search(line) or re.search(r"\s{2,}\d+\s*$", line):
                continue
            number, title = int(m[1]), re.sub(r"\s+", " ", m[2]).strip()
            if len(title) <= 110 and _is_title(number, title):
                candidates.setdefault(number, []).append((p, i, title))

    found, after = {}, (0, -1)
    for number in sorted(candidates):
        later = [c for c in candidates[number] if (c[0], c[1]) > after]
        if not later:
            continue
        want = expected.get(number)
        page, line, title = min(later, key=lambda c: (abs(c[0] - want), c)) if want else later[0]
        found[number] = SectionStart(page, line, title, confirmed=want == page)
        after = (page, line)
    return found
