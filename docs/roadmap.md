# Roadmap

What's done, what's next, what's not on the list.

## Done (v0.1 scaffold)

- Compose stack: app + Postgres + Ollama
- Schema: games, listings, snapshots, daily digests
- Adapter interfaces (`ListingSource`, `QuoteSource`)
- Classifier agent (Ollama, JSON-mode, with review-queue threshold)
- Aggregator + drift detection
- Summarizer agent (with non-LLM fallback)
- FastAPI + HTMX UI: index, per-game detail, review queue
- APScheduler-driven daily run
- CLI: `init`, `seed`, `run`, `pull-model`
- Test scaffolding for the aggregator

## Next (v0.2 — make it real)

1. **Wire up the real eBay fetch.** Token caching, paged search,
   `RawListing` mapping. Right now `EbaySoldAdapter.fetch()` returns `[]`.
2. **Wire up the real PriceCharting API call.** The adapter is structured;
   needs a key and a smoke test.
3. **Pricecharting ID resolver.** Right now we slugify the name. A small
   one-time agent task to look up each catalog title's PriceCharting ID and
   persist it would remove a class of bad joins.
4. **HTMX actions on the review queue:** approve / override condition /
   reject as fake, persisting to the listing record. Drives the
   "active learning" loop later.
5. **Sparkline per (game, condition)** on the detail page — Chart.js or a
   server-rendered SVG.

## Later (v0.3 — for Kind Tech specifically)

- **CSV import** for their actual inventory so the catalog matches what's on
  the shelf.
- **"Suggested price" column** combining drift signal, sample size, and a
  configurable margin.
- **Notifications** — daily digest to email or Slack on a webhook.
- **Multi-console.** Drop the `console="N64"` assumption; support SNES,
  Genesis, Saturn, etc. Mostly a config question — the agents and adapters
  don't care about the platform.

## Not planned

- Multi-tenancy. This is a single-shop tool. Multi-tenant means auth and
  per-tenant isolation, which is a different product.
- Predictive pricing models. The job is "are we charging the right price
  today?", not "what will Mario 64 be worth in 6 months?".
- A mobile app. The web UI is mobile-friendly; that's enough.
