# Put it on a server

Three containers: the application, its database, and Caddy, which holds the HTTPS certificate. Only Caddy can be reached from outside.

```
visitor -> Caddy (443, HTTPS) -> application -> Qdrant
                                      |-> OpenRouter
```

## What it needs

- A Linux server with 2 processors, **at least 4 GB of memory** (the search model takes about 3), 15 GB of disk, and Docker. No graphics card: a search takes about 0.3 second on two processors.
- A domain name that points to the server.
- An OpenRouter key **of its own, with a spending limit**, set at openrouter.ai. The limits below count questions, the one on the key counts money.

## First time

On the server:

```bash
git clone https://github.com/emin-ahmed/mining-report-assistant.git && cd mining-report-assistant
cp .env.example .env && nano .env          # the key and the domain name
mkdir -p data/qdrant
```

Send the filled database from the computer that has it. Filling it on two processors would take about 10 hours:

```bash
docker compose stop qdrant                 # so that no file changes while it is copied
rsync -az --info=progress2 data/qdrant/ user@server:mining-report-assistant/data/qdrant/
docker compose start qdrant
```

On the server again:

```bash
export COMPOSE_FILE=compose.prod.yaml
docker compose build
docker compose run --rm --no-deps app fetch    # the 39 reports, 603 MB, from the companies' sites
docker compose up -d                           # the first start downloads the search model, 2.3 GB
docker compose logs -f app                     # until it says Ready
curl https://your-domain/api/health            # {"status":"ok"}
```

`data/` must belong to user 1000, the first user of most servers. If not: `sudo chown -R 1000:1000 data`.

## Afterwards

| To | Do |
|---|---|
| Update | `git pull && docker compose up -d --build` |
| Go back | `git checkout <commit> && docker compose up -d --build`. The data is not touched |
| See what happens | `docker compose logs -f app`. One line for each question: result, model, cost, time. The question and the visitor are not written down |
| Change the limits | `QUESTIONS_PER_HOUR` for one visitor, `QUESTIONS_PER_DAY` for all, in `.env`, then `docker compose up -d`. A restart forgets the counts |
| Be told when it stops | Point an uptime monitor at `/api/health` |

The workflow `image` builds these containers on GitHub after each change, starts them with an empty database, and checks the page, the limit, and that the database cannot be reached from outside.
