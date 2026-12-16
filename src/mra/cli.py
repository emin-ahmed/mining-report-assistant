"""Command line: mra fetch | build | show."""

import argparse
import json
import sys

from .build import build
from .catalog import DATA, load_reports
from .download import IncompleteDownload, fetch


def cmd_fetch(args) -> int:
    failed = 0
    for report in load_reports():
        try:
            print(f"{report.id:26} {fetch(report)}")
        except IncompleteDownload as error:
            failed += 1
            print(f"{report.id:26} FAILED: {error}")
    return 1 if failed else 0


def cmd_build(args) -> int:
    results = build(load_reports())
    print(f"{'report':26} {'pages':>5} {'sections':>8} {'passages':>8} {'tables':>6} {'lost lines':>10}  to check")
    bad = 0
    for q in results:
        problems = []
        if q["pages"] != q["pages_expected"]:
            problems.append(f"expected {q['pages_expected']} pages")
        for key, label in (("sections_missing", "missing sections"), ("sections_unconfirmed", "unconfirmed sections"),
                           ("tables_missing", "missing tables")):
            if q[key]:
                problems.append(f"{label}: {q[key]}")
        if q["lines_lost"]:
            problems.append("text was lost")
        bad += bool(problems)
        print(f"{q['report']:26} {q['pages']:5} {q['sections_found']:5}/27 {q['passages']:8} {q['tables']:6} "
              f"{q['lines_lost']:10}  {'; '.join(problems) or 'ok'}")
    return 1 if bad else 0


def cmd_show(args) -> int:
    """Print the passages that start on one PDF page, to compare them with the PDF."""
    with open(DATA / "passages" / f"{args.report}.jsonl", encoding="utf-8") as f:
        found = [p for p in map(json.loads, f) if p["page"] <= args.page <= p["page_end"]]
    for p in found:
        where = f"{p['section']} {p['section_title']}" + (f" > {p['subsection']} {p['subsection_title']}" if p["subsection"] else "")
        print(f"--- {p['id']} [{p['kind']}] {where}\n{p['text']}\n")
    return 0 if found else 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="mra")
    commands = parser.add_subparsers(required=True)
    commands.add_parser("fetch", help="download the reports").set_defaults(run=cmd_fetch)
    commands.add_parser("build", help="split the reports into passages and check them").set_defaults(run=cmd_build)
    show = commands.add_parser("show", help="print the passages on one PDF page")
    show.add_argument("report")
    show.add_argument("page", type=int)
    show.set_defaults(run=cmd_show)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
