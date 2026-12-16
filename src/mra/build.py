"""Build passages for every report and record how well each one was read."""

import json
import re
from collections import Counter

from .catalog import DATA, Report
from .chunk import CAPTION, SUBHEAD, Passage, chunk_report, is_caption
from .parse import (HEADING, clean_pages, extract_pages, find_sections, printed_label, toc_entries)

CONTENTS_PAGES = 45  # contents always sit within the first pages


def read_report(report: Report) -> tuple[list[Passage], dict]:
    raw = extract_pages(report.pdf)
    labels = [printed_label(p) for p in raw]
    pages = clean_pages(raw)
    sections = find_sections(pages, labels, toc_entries(raw[:CONTENTS_PAGES]))
    passages = chunk_report(report.id, pages, sections, labels)
    return passages, _quality(report, pages, sections, passages)


def _quality(report: Report, pages, sections, passages) -> dict:
    first = min((s.page, s.line) for s in sections.values()) if sections else (1, 0)
    body = [(p, l) for p, lines in enumerate(pages, 1) for i, l in enumerate(lines) if (p, i) > first]
    by_page: dict[int, list[str]] = {}
    for passage in passages:
        for page in range(passage.page, passage.page_end + 1):
            by_page.setdefault(page, []).append(passage.text)
    lost = [(p, l.strip()) for p, l in body
            if len(l.split()) >= 3 and not SUBHEAD.match(l) and not HEADING.match(l)
            and not any(l.strip() in t for t in by_page.get(p, []))]
    captions = {CAPTION.match(l)[1] for _, l in body if is_caption(l)}
    return {
        "report": report.id, "pages": len(pages), "pages_expected": report.pages,
        "sections_found": sum(n <= 27 for n in sections),
        "sections_missing": [n for n in range(1, 28) if n not in sections],
        "sections_unconfirmed": [n for n, s in sections.items() if not s.confirmed],
        "passages": len(passages), "tables": len({p.table for p in passages if p.kind == "table"}),
        "tables_missing": sorted(captions - {p.table for p in passages}),
        "lines_lost": len(lost), "lines_lost_examples": lost[:5],
        "pages_without_text": sum(len(re.findall(r"\w+", " ".join(p))) < 20 for p in pages),
        "kinds": dict(Counter(p.kind for p in passages)),
    }


def build(reports: list[Report]) -> list[dict]:
    out = DATA / "passages"
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for report in reports:
        passages, quality = read_report(report)
        with open(out / f"{report.id}.jsonl", "w", encoding="utf-8") as f:
            for p in passages:
                f.write(json.dumps(p.as_dict(), ensure_ascii=False) + "\n")
        results.append(quality)
    (DATA / "quality.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return results
