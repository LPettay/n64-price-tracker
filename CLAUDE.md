# CLAUDE.md — n64-price-tracker

You are inside `/home/lance/n64-price-tracker`. Read this before doing work
in this repo.

## What this is

A daily N64 price tracker for a local retro game shop (Kind Technologies).
Free, open source, MIT, runs as three Docker containers on a single box:

- `app` — FastAPI + HTMX UI, embedded APScheduler, the daily pipeline.
- `db`  — Postgres 16.
- `ollama` — local LLM runtime; model is env-configurable.

Read `README.md`, then `docs/architecture.md`, then `docs/data-sources.md`.

## Layout

```
app/
  src/n64_tracker/
    config.py         pydantic-settings, all env vars live here
    db.py             SQLAlchemy 2.0 models + engine + init_schema
    cli.py            typer CLI: init, seed, run, pull-model
    api.py            FastAPI app + scheduler lifespan
    pipeline.py       run_daily() — the orchestrator
    seed.py           DEFAULT_GAMES list
    adapters/
      base.py         ListingSource / QuoteSource ABCs + RawListing/QuotedPrice
      ebay.py         eBay sold-listings adapter
      pricecharting.py  api + scrape modes
    agents/
      ollama.py       client wrapper, ensure_model(), chat_json()
      classifier.py   Listing → Condition + confidence + review flag
      aggregator.py   pure-Python median + drift detection
      summarizer.py   Daily digest writer (LLM + non-LLM fallback)
    templates/        Jinja2: base, index, game, review
    static/style.css
  tests/              pytest
docs/                 architecture, data-sources, roadmap
docker-compose.yml
.env.example
```

## Conventions

- **Python 3.12+, type hints everywhere.** Pydantic for IO, dataclasses for
  internal value objects.
- **Structlog JSON logs.** `log = structlog.get_logger()` at the top of each
  module; events as `module.action` (e.g. `pipeline.start`,
  `ebay.fetch.stub`).
- **Adapter contract:** adapters must never raise out to `pipeline.py`. On
  any failure, log a structured event and return an empty list. The
  pipeline must produce a valid daily digest even when individual sources
  return nothing.
- **Idempotency:** every listing has a unique `(source, source_id)`. Re-runs
  must not duplicate rows. The pipeline checks before insert.
- **Money in cents (int).** Never floats. `price_cents`, `median_cents`.
- **Local-first.** Cloud LLM APIs are out of scope by design. New features
  that seem to need GPT/Claude should be reshaped to use the local model.

## Common tasks

| Task | How |
|---|---|
| Run tests | `cd app && pytest` |
| Lint | `cd app && ruff check .` |
| One-off pipeline run | `docker compose exec app n64-tracker run` |
| Inspect DB | `docker compose exec db psql -U n64 -d n64_prices` |
| Pull model after changing it | `docker compose exec app n64-tracker pull-model` |

## Boundaries

- HTMX + Jinja is the UI layer. No JS framework.
- APScheduler is the job system. No Celery/RQ/Dramatiq.
- Every external source implements `ListingSource` or `QuoteSource`. The
  pipeline does not branch on source type.
- Schema changes require an Alembic migration past v0.

## Outstanding setup tasks

These are not architecture; they're pending one-time setup. Track in the
session board, not here:

- eBay Marketplace Insights API approval
- PriceCharting API token request
- GPU presence on deploy box → `OLLAMA_MODEL` choice
