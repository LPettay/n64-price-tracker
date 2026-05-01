# Data sources

Two upstream sources feed the tracker. Each has a different shape — eBay
gives us many noisy listings; PriceCharting gives us one quoted number — and
the system reconciles them.

## eBay (sold listings)

**API:** [Browse API](https://developer.ebay.com/api-docs/buy/browse/) +
[Marketplace Insights API](https://developer.ebay.com/api-docs/buy/marketplace-insights/overview.html)
(beta — required for sold-listing access).

**Setup:**
1. Create a developer account at https://developer.ebay.com/ (free).
2. Create an app keyset; you'll get an `App ID`, `Cert ID`, and `Dev ID`.
3. **Marketplace Insights requires application** — submit through the
   developer portal explaining the use case (price tracking for a retro game
   shop). Approval typically takes a few days.
4. Drop the credentials into `.env`.

**Auth:** OAuth2 client-credentials flow. Get an application access token
from `/identity/v1/oauth2/token`, cache it for ~2 hours.

**Query shape:** filter by category 139973 (Video Games) and a query string
matching the title plus "nintendo 64". The adapter currently only stubs this
— see `adapters/ebay.py`.

**Why sold listings, not active:** active listings are aspirational ("I'd
like $500 for this"). Sold listings are what the market actually paid. For a
shop pricing inventory, only sold matters.

## PriceCharting

Two integration modes, picked by `PRICECHARTING_MODE`:

### `api` mode (preferred)

**API:** https://www.pricecharting.com/api-documentation
- `GET https://www.pricecharting.com/api/product?t={token}&q={query}`
- `GET https://www.pricecharting.com/api/product?t={token}&id={pricecharting_id}`

Returns JSON with `loose-price`, `cib-price`, `new-price` (in cents).

**Setup:** PriceCharting grants tokens for non-commercial use on request —
email them describing the project (they're known to be permissive about
hobbyist / shop tools). Set `PRICECHARTING_API_KEY` in `.env`.

### `scrape` mode (fallback)

For getting started before an API token is approved. Fetches the public
game page HTML and parses `#used_price`, `#complete_price`, `#new_price`.

Constraints:
- Honor a 1+ second delay between requests (the adapter currently doesn't —
  add `time.sleep(1)` in the loop if you have a large catalog).
- Identify yourself in `User-Agent` so they can contact you if you're
  causing problems.
- Switch to `api` mode as soon as you have a token. Scraping is brittle
  and impolite at scale.

## Reconciliation

Both sources land in the `listings` table. The aggregator builds
`PriceSnapshot`s per `(game, source, condition)`. Drift detection compares
the eBay sold median against the PriceCharting quoted price for the same
condition. Anything beyond `DRIFT_THRESHOLD` (default 15%) shows up in the
daily digest as a "mover."

This is the actual product: not "what's the price?" but "where does the
catalog disagree with the live market?"

## Adding a new source

1. Subclass `ListingSource` (for transactional sources) or `QuoteSource`
   (for reference-price sources) in `adapters/`.
2. Register in `pipeline.run_daily()`.
3. Add credentials to `.env.example` and `config.py`.
4. Document here.
