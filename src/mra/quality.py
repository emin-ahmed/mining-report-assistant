"""Measure how completely a report was read, using evidence that does not come from the reader itself."""

import re
from collections import Counter

from .catalog import Report
from .chunk import CAPTION, SUBHEAD, TABLE_NUMBER, Passage, is_caption
from .parse import BROKEN_FONT, HEADING


def same_number(table: str) -> str:
    """One spelling for a table number: 15.1, 15–1 and 15-1 are the same table."""
    return re.sub(r"[.–—]", "-", table)


def listed_tables(contents: list[str]) -> set[str]:
    """Table numbers named in the report's own contents pages."""
    return {same_number(m[1]) for page in contents for line in page.splitlines()
            if (m := re.match(TABLE_NUMBER, line, re.I))}


def picture_tables(passages: list[Passage]) -> list[str]:
    """Tables with a caption but no rows, because the rows are an image in the PDF."""
    def has_rows(p: Passage) -> bool:
        return any(len(re.split(r"\s{2,}", line.strip())) >= 2 for line in p.text.splitlines()[1:])
    tables = [p for p in passages if p.kind == "table"]
    readable = {p.table for p in tables if has_rows(p)}
    return sorted({p.table for p in tables} - readable)


def measure(report: Report, raw: list[str], pages: list[list[str]], sections: dict, passages: list[Passage]) -> dict:
    starts = {(s.page, s.line) for s in sections.values()}
    first = min(starts, default=(1, 0))
    body = [(p, l) for p, lines in enumerate(pages, 1) for i, l in enumerate(lines)
            if (p, i) > first and (p, i) not in starts]
    by_page: dict[int, list[str]] = {}
    for passage in passages:
        for page in range(passage.page, passage.page_end + 1):
            by_page.setdefault(page, []).append(passage.text)
    lost = [(p, l.strip()) for p, l in body
            if len(l.split()) >= 3 and not SUBHEAD.match(l) and not HEADING.match(l)
            and not any(l.strip() in t for t in by_page.get(p, []))]
    found = {same_number(p.table) for p in passages if p.table}
    captions = {same_number(CAPTION.match(l)[1]) for _, l in body if is_caption(l)}
    listed = listed_tables(raw[:first[0] - 1])
    return {
        "report": report.id, "pages": len(pages), "pages_expected": report.pages,
        "sections_found": sum(n <= 27 for n in sections),
        "sections_missing": [n for n in range(1, 28) if n not in sections],
        "sections_unconfirmed": [n for n, s in sections.items() if n <= 27 and not s.confirmed],
        "passages": len(passages), "kinds": dict(Counter(p.kind for p in passages)),
        "tables": len(found), "tables_missing": sorted(captions - found),
        "tables_listed": len(listed), "tables_listed_not_found": sorted(listed - found),
        "tables_as_pictures": picture_tables(passages),
        "lines_lost": len(lost), "lines_lost_examples": lost[:5],
        "lines_unreadable": sum(bool(BROKEN_FONT.search(p.text)) for p in passages),
        "pages_without_text": [i for i, p in enumerate(raw, 1) if len(re.findall(r"\w+", p)) < 20],
    }


def problems(q: dict) -> list[str]:
    """Faults in our reading. A report's own gaps are listed in its notes instead."""
    out = []
    if q["pages"] != q["pages_expected"]:
        out.append(f"expected {q['pages_expected']} pages")
    for key, label in (("sections_missing", "missing sections"), ("sections_unconfirmed", "unconfirmed sections"),
                       ("tables_missing", "missing tables")):
        if q[key]:
            out.append(f"{label}: {q[key]}")
    if q["lines_lost"]:
        out.append("text was lost")
    if q["lines_unreadable"]:
        out.append("unreadable text")
    return out


def as_markdown(results: list[dict], reports: list[Report]) -> str:
    notes = {r.id: r.notes for r in reports}
    total = {k: sum(q[k] for q in results) for k in ("pages", "passages", "tables")}
    rows = "\n".join(
        f"| {q['report']} | {q['pages']:,} | {q['sections_found']}/27 | {q['passages']:,} | {q['tables']} | "
        f"{len(q['tables_listed_not_found'])} of {q['tables_listed']} | {len(q['tables_as_pictures'])} | "
        f"{len(q['pages_without_text'])} |" for q in results)
    explained = "\n".join(f"- **{q['report']}**: {notes[q['report']]}" for q in results if notes.get(q["report"]))
    pictures = "\n".join(f"- **{q['report']}**: {', '.join(q['tables_as_pictures'])}" for q in results if q["tables_as_pictures"])
    return f"""# How well each report was read

Written by `mra build`. {len(results)} reports, {total['pages']:,} pages, {total['passages']:,} passages, {total['tables']:,} tables.

- **Listed, not found** compares the tables we read with the list of tables in the report's own contents pages.
- **Picture tables** have a caption in text but rows stored as an image, so their figures cannot be searched.
- **Pages without text** are maps, charts, scanned certificates and blank pages.

| Report | Pages | Sections | Passages | Tables | Listed, not found | Picture tables | Pages without text |
|---|---|---|---|---|---|---|---|
{rows}

## Notes on single reports

{explained}

## Picture tables

{pictures}
"""
