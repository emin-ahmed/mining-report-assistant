"""Command line: mra fetch | build | show | load | search | ask | serve | eval | eval-answers."""

import argparse
import json
import sys
from collections import Counter

from .answer import answer, as_text
from .build import build
from .catalog import DATA, load_reports
from .download import IncompleteDownload, fetch
from .evaluate import grade, load_questions, summary, where_found
from .index import load
from .model import DEFAULT, MODELS, ModelError, OpenRouter, OutOfCredit
from .quality import problems
from .retrieve import find_cards, passages_per_report
from .settings import Limits, Settings
from .understand import Filters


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
    hits = find_cards(client, model, args.question, load_reports(), Filters(args.mine, args.country, args.year),
                      all_editions=args.all_editions, limit=args.limit, only=args.only)
    for rank, p in enumerate(hits, 1):
        title = p["text"].strip().splitlines()[0].strip()
        print(f"{rank}. {p['mine']} ({p['effective_date']}) PDF page {p['page']}, section {p['section']} [{p['kind']}] {title[:90]}")
    return 0 if hits else 1


def cmd_ask(args) -> int:
    """Answer a question, with the report and page of every fact."""
    client, model = _database()
    reports = load_reports()
    filters = Filters(args.mine, args.country, args.year)
    cards = find_cards(client, model, args.question, reports, filters)
    try:
        result = answer(args.question, cards, OpenRouter(args.model), reports, filters)
    except ModelError as error:
        print(error, file=sys.stderr)
        return 2
    print(as_text(result, reports))
    if args.details:
        for claim in result.first_failures:
            print(f"sent back: {claim['text']} ({'; '.join(claim['problems'])})")
        for claim in result.removed:
            print(f"removed: {claim['text']} ({'; '.join(claim['problems'])})")
        print(f"{result.model}: {result.status}, {result.calls} calls, ${result.cost:.5f}, {result.seconds:.1f} s")
    return 0 if result.status == "answered" else 1


def cmd_serve(args) -> int:
    """Start the web application. The search model is loaded once and stays ready."""
    import logging
    from functools import lru_cache
    from threading import Lock

    import uvicorn

    from .api import WEB, create_app
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
    logging.getLogger("mra").setLevel(logging.INFO)
    client, model = _database()
    reports, one_at_a_time, settings = load_reports(), Lock(), Settings.read()

    def find(question: str, filters: Filters) -> list[dict]:
        with one_at_a_time:  # the search model is not made for two questions at once
            return find_cards(client, model, question, reports, filters)

    if not WEB.exists():
        print("The page is not built yet: cd web && npm install && npm run build", file=sys.stderr)
    print(f"Ready: http://localhost:{args.port}  (Ctrl+C to stop)", file=sys.stderr)
    app = create_app(find, lru_cache(lambda: OpenRouter(args.model)), reports, passages_per_report(client), allowed_hosts=settings.allowed_hosts,
                     limits=Limits(settings.questions_per_hour, settings.questions_per_day), check_database=client.get_collections)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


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


def cmd_eval_answers(args) -> int:
    """Write and grade an answer to every test question. Each call costs a little money."""
    split = "held-back" if args.held_back else "development"
    client, model = _database()
    reports, writer, rows = load_reports(), OpenRouter(args.model), []
    for question in load_questions(split):
        if args.question and question["id"] not in args.question:
            continue
        cards = find_cards(client, model, question["question"], reports)
        try:
            result = answer(question["question"], cards, writer, reports)
            verdict = grade(question, result)
        except OutOfCredit as error:
            print(f"Stopped at {question['id']}. {error}", file=sys.stderr)
            break
        except ModelError as error:
            result, verdict = None, f"error: {error}"
        rows.append({"id": question["id"], "kind": question["kind"], "grade": verdict, "expected": question["answer"]} | (
            {"status": result.status, "shown": as_text(result, reports), "cost": result.cost, "seconds": round(result.seconds, 1),
             "calls": result.calls,
             "claims": [{"text": c["text"], "quotes": c["quotes"], "card": c["card"]["id"]} for c in result.claims], "first_failures": result.first_failures, "removed": result.removed} if result else {}))
        print(f"{question['id']:24} {verdict}", flush=True)
    done = [r for r in rows if "cost" in r]
    if not done:
        return 2
    folder = DATA / "answers"
    folder.mkdir(exist_ok=True)
    (folder / f"{split}-{args.model}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{writer.name}: " + ", ".join(f"{verdict} {n}" for verdict, n in Counter(r["grade"] for r in rows).most_common()))
    print(f"cost ${sum(r['cost'] for r in done):.4f}, median {sorted(r['seconds'] for r in done)[len(done) // 2]} s, "
          f"claims removed by the checks {sum(len(r['removed']) for r in done)}")
    return 0


def _database():
    from qdrant_client import QdrantClient

    from .embed import Embedder
    print("Starting the search model. This takes a few seconds...", file=sys.stderr)
    return QdrantClient(Settings.read().qdrant_url), Embedder()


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
    find.add_argument("--year", type=int, help="year of the effective date of the report")
    find.add_argument("--all-editions", action="store_true", help="include older reports of the same mine")
    find.add_argument("--only", choices=["meaning", "keywords"], help="run one half of the search alone")
    find.add_argument("--limit", type=int, default=8)
    find.set_defaults(run=cmd_search)
    ask = commands.add_parser("ask", help="answer a question, with the report and page of every fact")
    ask.add_argument("question")
    ask.add_argument("--mine")
    ask.add_argument("--country")
    ask.add_argument("--year", type=int, help="year of the effective date of the report")
    ask.add_argument("--model", choices=list(MODELS), default=DEFAULT)
    ask.add_argument("--details", action="store_true", help="also show the cost and the claims that were removed")
    ask.set_defaults(run=cmd_ask)
    serve = commands.add_parser("serve", help="start the web application")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--host", default="127.0.0.1", help="0.0.0.0 inside a container, behind a reverse proxy")
    serve.add_argument("--model", choices=list(MODELS), default=DEFAULT)
    serve.set_defaults(run=cmd_serve)
    score = commands.add_parser("eval", help="score the search on the test questions")
    score.add_argument("--held-back", action="store_true", help="use the questions kept for the final score")
    score.add_argument("--only", choices=["meaning", "keywords"], help="score one half of the search alone")
    score.set_defaults(run=cmd_eval)
    written = commands.add_parser("eval-answers", help="write and grade an answer to every test question")
    written.add_argument("--held-back", action="store_true", help="use the questions kept for the final score")
    written.add_argument("--model", choices=list(MODELS), default=DEFAULT)
    written.add_argument("--question", action="append", help="only this question id. Can be repeated")
    written.set_defaults(run=cmd_eval_answers)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
