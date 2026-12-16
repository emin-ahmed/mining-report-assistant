"""Build passages for every report and record how well each one was read."""

import json
from concurrent.futures import ProcessPoolExecutor

from .catalog import DATA, ROOT, Report
from .chunk import Passage, chunk_report, join_captions, lift_captions
from .parse import blank_contents, clean_pages, extract_pages, find_sections, page_labels, toc_entries
from .quality import as_markdown, measure

CONTENTS_PAGES = 45  # contents always sit within the first pages


def read_report(report: Report) -> tuple[list[Passage], dict]:
    raw = extract_pages(report.pdf)
    labels = page_labels(raw)
    pages = lift_captions(join_captions(blank_contents(clean_pages(raw))))
    sections = find_sections(pages, labels, toc_entries(raw[:CONTENTS_PAGES]))
    passages = chunk_report(report.id, pages, sections, labels)
    return passages, measure(report, raw, pages, sections, passages)


def build(reports: list[Report]) -> list[dict]:
    out = DATA / "passages"
    out.mkdir(parents=True, exist_ok=True)
    results = []
    with ProcessPoolExecutor() as pool:
        for report, (passages, quality) in zip(reports, pool.map(read_report, reports)):
            with open(out / f"{report.id}.jsonl", "w", encoding="utf-8") as f:
                for p in passages:
                    f.write(json.dumps(p.as_dict(), ensure_ascii=False) + "\n")
            results.append(quality)
    (DATA / "quality.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "docs" / "quality.md").write_text(as_markdown(results, reports), encoding="utf-8")
    return results
