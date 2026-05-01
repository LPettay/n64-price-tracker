# Architecture

This is a small system. The shape matters more than the size.

## Goals

1. **Cheap to run.** A single box, three containers, no SaaS.
2. **Cheap to understand.** Anyone who reads the codebase should be able to
   follow the daily pipeline end-to-end in under 30 minutes.
3. **Honest.** Surface low-confidence outputs as a review queue rather than
   smoothing them out — Kind Tech needs to trust the numbers.

## Services

```
                 ┌─────────────┐
                 │   browser   │
                 └──────┬──────┘
                        │ http :8000
                  ┌─────▼─────┐
                  │   app     │ FastAPI + APScheduler + agents + adapters
                  │ (Python)  │
                  └─┬───┬───┬─┘
              :5432 │   │   │ :11434
        ┌───────────┘   │   └──────────────┐
   ┌────▼────┐     ┌────▼─────┐      ┌─────▼────┐
   │  db     │     │ external │      │  ollama  │
   │ Postgres│     │ eBay /PC │      │ (LLM)    │
   └─────────┘     └──────────┘      └──────────┘
```

The `app` container is the only thing that talks to anything. There is no
queue and no separate worker; the daily pipeline runs in-process via
APScheduler. This is fine for one shop's catalog (~hundreds of titles, a few
thousand listings/day). When it isn't, splitting `app` into `web` and `worker`
is a 30-minute change.

## Data flow (one daily pass)

1. `pipeline.run_daily()` iterates each `Game` in the catalog.
2. For each, the **eBay adapter** pulls sold listings from the trailing window.
3. New listings (deduped by `(source, source_id)`) get **classified** by the
   Ollama agent and persisted with `condition`, `confidence`, and a
   `flagged_for_review` flag.
4. The **PriceCharting adapter** fetches quoted prices and persists them as
   listings with `source=pricecharting` so the snapshot code can treat them
   uniformly.
5. The **aggregator** computes a `PriceSnapshot` per `(game, source,
   condition)` from today's listings, and runs **drift detection** between
   eBay median and PriceCharting quoted price.
6. The **summarizer agent** writes the daily digest in markdown; it lands in
   `daily_digests` for the UI to render.

## Why these choices

### Postgres over SQLite
A single Docker volume is fine, but Postgres gives us window functions for
trailing-median work later, and lets a future "shop dashboard" service read
without filesystem coupling.

### Ollama instead of cloud LLMs
Lance's brief: local AI agents. Also: classifying eBay listings is a
small-model job; spending OpenAI tokens on `"is this CIB?"` is silly. The
model is env-configurable so the same compose file works on a CPU box
(qwen2.5:3b), a beefy desktop (qwen2.5:7b), or a GPU rig (qwen2.5:14b).

### APScheduler embedded in the app process
A `cron` container that exec's into another container is brittle. APScheduler
runs in the same process that owns the database session and emits the same
structured logs. If the app dies, no jobs run — exactly what we want.

### HTMX + Jinja, no JS framework
The UI is tables and a digest pane. Adding Next.js for that would triple the
build complexity. HTMX gives us partial-update interactions
(approve/reject in the review queue, refresh-on-demand) without a build step.

## Adapter interface

Sources live behind two abstract bases in `adapters/base.py`:

- `ListingSource` — yields individual listings (eBay sold, etc.)
- `QuoteSource` — yields one reference price per (game, condition)
   (PriceCharting)

To add a source — say, Heritage Auctions for high-end CIB sales — implement
the appropriate base class, register it in `pipeline.py`, and the rest of
the system handles it.

## What's deliberately not here

- **No background queue (Celery / RQ / Dramatiq).** APScheduler covers the
  one job we have.
- **No ORM migrations beyond `create_all`.** Alembic is wired up for when
  schema changes start mattering; for the current single-machine setup,
  `create_all` is enough.
- **No multi-tenancy.** This is one shop's tracker. Multi-tenant would mean a
  `tenant_id` on every table and auth on every route. Not yet.
- **No notifications.** Kind Tech checks the dashboard. Slack/email/SMS
  hooks are a `notify/` module away when there's a real ask.
