# Mining report assistant

Ask a question about Africa's mines. The tool searches 13,720 pages of public technical reports, answers, and shows the page the answer comes from. You do not need to know which report holds it.

![The answer on the left, with its source. On the right, the page of the report with the quoted words marked](docs/screenshot.png)

**Why it can be trusted.** A language model writes the answer, but it never has the last word. Code checks that every quote is in the report and that every number is in a quote. A claim that fails is removed. When the reports do not hold the answer, the tool says so. The quoted words are marked on the page, so a reader can check them in seconds.

**Status:** working, in English and French. The final score, on 24 questions kept aside and never used while building, is next. How quality is measured, and what the checks still miss, is in [docs/design.md](docs/design.md).

## Built with

| Part | Technology |
|---|---|
| Reading the PDFs | Python, Poppler |
| Search | Qdrant, with `BAAI/bge-m3` for meaning and BM25 for keywords. Both run on your machine |
| Writing | An open-weight model through OpenRouter: DeepSeek V4.1 Flash, or GLM-5.3 on its free tier |
| Server | FastAPI |
| Page | React, TypeScript, Vite |
| Checks | pytest, Vitest, GitHub Actions |

## Reports

39 reports, 33 mines and projects, 9 countries, 13,720 pages. Years are those of the effective date. When a mine has several reports, the newest is used unless the question asks about an older one.

| Country | Mines and projects |
|---|---|
| Burkina Faso | Essakane (2023, 2019, 2018), Mana (2017), Natougou (2016), Sanbrado (2019) |
| Côte d'Ivoire | Agbaou (2023), Assafou (2024), Bonikro (2023), Ity (2019), Lafigué (2022), Sissingué (2015), Séguéla (2020), Yaouré (2017) |
| Democratic Republic of the Congo | Kibali (2025) |
| Ethiopia | Kurmuk (2023) |
| Ghana | Asanko (Dec 2022, Feb 2022), Bibiani (2023, 2022), Chirano (2021), Edikan (2021), Kubi (2022), Namdini (2018), Prestea (2017), Tarkwa (2021), Wassa (2020) |
| Mali | Fekola (2023), Kalana (2020), Loulo-Gounkoto (2022), Sadiola (2023) |
| Mauritania | Guelb Moghrein (2016), Tasiast (2024, 2019) |
| Senegal | Massawa (2018), Sabodala (2017), Sabodala-Massawa (2025, 2021) |
| Zambia | Lumwana (2024) |

Links, dates and ownership are in [reports.yaml](reports.yaml). [docs/quality.md](docs/quality.md) shows how completely each report was read, including the tables that are only pictures and cannot be searched.

The reports belong to the companies that published them. This repository holds links to them, not copies.

## Run it

Needs [uv](https://docs.astral.sh/uv/), Docker, Node 22 or newer, `curl`, and Poppler (`sudo apt install poppler-utils`). An NVIDIA card with 6 GB makes loading much faster but is not required.

```bash
uv run mra fetch                     # download the reports and check each file
uv run mra build                     # split them into passages and check the result
uv run mra show essakane-2023 198    # print what was read from one PDF page
docker compose up -d                 # start the Qdrant database, reachable from this machine only
uv run mra load                      # load the passages. Running it again adds only what changed
(cd web && npm ci && npm run build)  # build the page
uv run mra serve                     # open http://localhost:8000
```

Everything also works from the command line:

```bash
uv run mra search "How did Tasiast reserves change between 2019 and 2024?"
uv run mra search "Quelles sont les réserves de Fekola ?"
uv run mra ask "What are the reserves at Tasiast?"   # needs an OpenRouter key, see below
uv run mra eval                      # score the search on the development questions
uv run mra eval-answers              # write and grade an answer to each of them. Costs a few cents
uv run python eval/forge.py           # damage good claims on purpose, and count how many are refused
uv run pytest
(cd web && npm test)
```

To work on the page, run `npm run dev` in `web/` beside `uv run mra serve`. Other programs can use the server too: its three addresses are described at `http://localhost:8000/docs`.

Each question, with the 8 passages found for it, is sent to an open-weight model through [OpenRouter](https://openrouter.ai). Put `OPENROUTER_API_KEY=your-key` in a file named `.env`, which git ignores. Without credit, `--model glm` uses a free model, within OpenRouter's daily limit; its hosts may keep what is sent. Everything else runs on your machine.

To put it on a server, see [docs/deploy.md](docs/deploy.md). The design and its reasons are in [docs/design.md](docs/design.md).
