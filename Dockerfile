# The application in a box: the web page, the server, and Poppler. The reports, the passages and the search model are
# large and belong to the machine, so they stay outside, in /app/data.

FROM node:26-slim AS page
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --ignore-scripts
COPY web ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils curl ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Rented servers have no graphics card. The ordinary torch brings gigabytes of code for one, so the processor-only build of
# the same version is installed, and everything else exactly as locked.
RUN uv export --locked --no-dev --no-emit-project --no-hashes -o /tmp/all.txt -q \
 && uv export --locked --no-dev --no-emit-project --no-hashes --prune torch -o /tmp/rest.txt -q \
 && uv pip install --system --no-cache --index-url https://download.pytorch.org/whl/cpu "$(grep -oE '^torch==[0-9.]+' /tmp/all.txt)+cpu" \
 && uv pip install --system --no-cache --no-deps -r /tmp/rest.txt
COPY src ./src
COPY reports.yaml ./
COPY --from=page /web/dist ./web/dist

RUN useradd --uid 1000 --create-home app && mkdir data && chown app data
USER app
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 HF_HOME=/app/data/models
EXPOSE 8000
# Loading the search model takes a while, and the first start downloads it
HEALTHCHECK --interval=30s --timeout=5s --start-period=15m CMD curl -fs http://localhost:8000/api/health || exit 1
ENTRYPOINT ["python", "-m", "mra.cli"]
CMD ["serve", "--host", "0.0.0.0"]
