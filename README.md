# n64-price-tracker

Daily price tracking for Nintendo 64 games, aggregated from eBay sold listings and
PriceCharting, classified and reconciled by local AI agents, served from a small
self-hosted web UI.

Built to help [Kind Technologies](https://kindtechnologies.com/) — a local retro
game shop — keep their N64 inventory priced accurately without manual
spreadsheet work. Free, open source, runs on a single box.

## What it does

Once a day, on a cron:

1. **Pull** — eBay sold listings (last N days) and PriceCharting quoted prices
   for each tracked title.
2. **Classify** — a local LLM reads each eBay listing's title and description and
   tags it: `loose / cib / sealed / box-only / manual-only`, with a confidence
   score. Low-confidence listings get flagged for human review.
3. **Aggregate** — per title, per condition, compute the eBay sold median over
   the trailing window. Compare against the PriceCharting quoted price; flag
   meaningful drift.
4. **Summarize** — an agent writes a short daily digest of movers, new
   listings, and suspected fakes.
5. **Serve** — a small FastAPI + HTMX UI shows per-title price history,
   sortable tables, the daily digest, and a review queue for flagged listings.

## Stack

- **Python 3.12 + FastAPI** — single app process, embedded scheduler.
- **Postgres 16** — listings, snapshots, review state.
- **Ollama** — local model runtime; model is env-configurable.
- **Docker Compose** — three services: `app`, `db`, `ollama`.
- **HTMX + Jinja** — server-rendered UI, no JS build step.

See [`docs/architecture.md`](docs/architecture.md) for the why behind these
choices and [`docs/data-sources.md`](docs/data-sources.md) for the eBay /
PriceCharting integration notes.

## Quick start

```bash
cp .env.example .env
# edit .env — set EBAY_APP_ID, PRICECHARTING_API_KEY (or scrape mode), OLLAMA_MODEL
docker compose up -d
docker compose exec app n64-tracker init    # create schema, seed game list
docker compose exec app n64-tracker run     # one-shot daily pipeline
# UI at http://localhost:8000
```

The first `docker compose up` will pull the Ollama model — that can take a
while depending on size. Default is `qwen2.5:7b` (good balance, needs ~6GB
RAM). Drop to `qwen2.5:3b` if you're CPU-only or tight on memory; bump to
`qwen2.5:14b` if you have a recent NVIDIA GPU.

## Status

Early scaffold. The shape is here; the adapters and agents are stubs. See
[`docs/roadmap.md`](docs/roadmap.md) for what's next.

## License

MIT. Use it, fork it, deploy it for your own shop.
