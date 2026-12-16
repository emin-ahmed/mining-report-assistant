# Mining report assistant

Ask a question about an African mine and get an answer from its public technical report, with the report and page.

**Status:** in development. Reading and splitting the reports works. Search and answers are next.

## Reports read so far

| Mine | Country | Operator | Effective date | Pages |
|---|---|---|---|---|
| Essakane | Burkina Faso | IAMGOLD | 30 Sep 2023 | 262 |
| Fekola | Mali | B2Gold | 31 Dec 2023 | 360 |
| Loulo-Gounkoto | Mali | Barrick | 31 Dec 2022 | 429 |
| Sabodala-Massawa | Senegal | Endeavour Mining | 31 Dec 2025 | 807 |
| Tasiast | Mauritania | Kinross | 31 Dec 2024 | 255 |

The reports belong to the companies that published them. This repository holds links to them, not copies.

## Run it

Needs [uv](https://docs.astral.sh/uv/), `curl`, and Poppler (`sudo apt install poppler-utils`).

```bash
uv run mra fetch                     # download the reports and check each file
uv run mra build                     # split them into passages and check the result
uv run mra show essakane-2023 198    # print what was read from one PDF page
uv run pytest
```

The design and its reasons are in [docs/design.md](docs/design.md).
