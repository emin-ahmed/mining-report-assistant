# Mining report assistant

Ask a question about an African mine and get an answer from its public technical report, with the report and page.

**Status:** in development. Reading, searching and answering with checked citations work, in English and French. The demo and the final score, on questions kept aside, are next.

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

Needs [uv](https://docs.astral.sh/uv/), Docker, `curl`, and Poppler (`sudo apt install poppler-utils`). An NVIDIA card with 6 GB makes loading much faster but is not required.

```bash
uv run mra fetch                     # download the reports and check each file
uv run mra build                     # split them into passages and check the result
uv run mra show essakane-2023 198    # print what was read from one PDF page
docker compose up -d                 # start the Qdrant database, reachable from this machine only
uv run mra load                      # load the passages. Running it again adds only what changed
uv run mra search "How did Tasiast reserves change between 2019 and 2024?"
uv run mra search "Quelles sont les réserves de Fekola ?"
uv run mra ask "What are the reserves at Tasiast?"   # needs an OpenRouter key, see below
uv run mra eval                      # score the search on the development questions
uv run mra eval-answers              # write and grade an answer to each of them. Costs a few cents
uv run python eval/forge.py           # damage good claims on purpose, and count how many are refused
uv run pytest
```

`mra ask` sends the question and the 8 passages found to an open-weight model through [OpenRouter](https://openrouter.ai). Put `OPENROUTER_API_KEY=your-key` in a file named `.env`, which git ignores. Everything else runs on your machine.

The design and its reasons are in [docs/design.md](docs/design.md).
