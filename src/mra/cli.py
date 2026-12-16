"""Command line: mra fetch | build | show | load | search | eval."""

import argparse
import json
import sys

from .build import build
from .catalog import DATA, load_reports
from .download import IncompleteDownload, fetch
from .evaluate import load_questions, summary, where_found
from .index import URL, load
from .quality import problems
from .retrieve import find_cards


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
        found = problems(q)
        bad += bool(found)
        print(f"{q['report']:26} {q['pages']:5} {q['sections_found']:5}/27 {q['passages']:8} {q['tables']:6} "
              f"{q['lines_lost']:10}  {'; '.join(found) or 'ok'}")
    return 1 if bad else 0


def cmd_show(args) -> int:
    """Print the passages that start on one PDF page, to compare them with the PDF."""
    with open(DATA / "passages" / f"{args.report}.jsonl", encoding="utf-8") as f:
        found = [p for p in map(json.loads, f) if p["page"] <= args.page <= p["page_end"]]
    for p in found:
        where = f"{p['section']} {p['section_title']}" + (f" > {p['subsection']} {p['subsection_title']}" if p["subsection"] else "")
        print(f"--- {p['id']} [{p['kind']}] {where}\n{p['text']}\n")
    return 0 if found else 1


def cmd_load(args) -> int:
    """Put every passage in the database. Running it again only adds what changed."""
    client, model = _database()
    result = load(client, load_reports(), model, progress=lambda done, total: print(f"\r{done:,} of {total:,} embedded", end="", flush=True))
    print("\n" + ", ".join(f"{name} {count:,}" for name, count in result.items()))
    return 0


def cmd_search(args) -> int:
    client, model = _database()
    hits = find_cards(client, model, args.question, load_reports(), mine=args.mine, country=args.country,
                      all_editions=args.all_editions, limit=args.limit, only=args.only)
    for rank, p in enumerate(hits, 1):
        title = p["text"].strip().splitlines()[0].strip()
        print(f"{rank}. {p['mine']} ({p['effective_date']}) PDF page {p['page']}, section {p['section']} [{p['kind']}] {title[:90]}")
    return 0 if hits else 1


def cmd_eval(args) -> int:
    """Score the search on the questions in eval/questions.yaml."""
    client, model = _database()
    reports = load_reports()
    found = [(q, where_found(q, find_cards(client, model, q["question"], reports, only=args.only)))
             for q in load_questions("held-back" if args.held_back else "development") if q["evidence"]]
    for question, ranks in found:
        if None in ranks["card"]:
            print(f"missed  {question['id']}: {question['question']}")
    print(f"{'in the top 8':14} {'questions':>9} {'right page':>10} {'right card':>10}")
    for group, row in summary(found).items():
        print(f"{group:14} {row['questions']:9} {row['page']:10} {row['card']:10}")
    return 0


def _database():
    from qdrant_client import QdrantClient

    from .embed import Embedder
    return QdrantClient(URL), Embedder()


def main() -> int:
    parser = argparse.ArgumentParser(prog="mra")
    commands = parser.add_subparsers(required=True)
    commands.add_parser("fetch", help="download the reports").set_defaults(run=cmd_fetch)
    commands.add_parser("build", help="split the reports into passages and check them").set_defaults(run=cmd_build)
    show = commands.add_parser("show", help="print the passages on one PDF page")
    show.add_argument("report")
    show.add_argument("page", type=int)
    show.set_defaults(run=cmd_show)
    commands.add_parser("load", help="load the passages into the vector database").set_defaults(run=cmd_load)
    find = commands.add_parser("search", help="find the passages that best match a question")
    find.add_argument("question")
    find.add_argument("--mine")
    find.add_argument("--country")
    find.add_argument("--all-editions", action="store_true", help="include older reports of the same mine")
    find.add_argument("--only", choices=["meaning", "keywords"], help="run one half of the search alone")
    find.add_argument("--limit", type=int, default=8)
    find.set_defaults(run=cmd_search)
    score = commands.add_parser("eval", help="score the search on the test questions")
    score.add_argument("--held-back", action="store_true", help="use the questions kept for the final score")
    score.add_argument("--only", choices=["meaning", "keywords"], help="score one half of the search alone")
    score.set_defaults(run=cmd_eval)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
