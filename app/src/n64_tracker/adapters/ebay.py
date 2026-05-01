"""eBay sold-listings adapter.

Implementation note (stub): eBay's Marketplace Insights API exposes sold
listings via `/buy/marketplace_insights/v1_beta/item_sales/search`. Requires a
production keyset and an application granted Marketplace Insights access
(request via the developer portal).

Until a real keyset is configured, `fetch()` returns an empty list so the
pipeline can run end-to-end against PriceCharting alone.
"""

from __future__ import annotations

import structlog

from n64_tracker.adapters.base import ListingSource, RawListing
from n64_tracker.config import settings
from n64_tracker.db import Source

log = structlog.get_logger()


class EbaySoldAdapter(ListingSource):
    name = "ebay"

    def __init__(self) -> None:
        self.app_id = settings.ebay_app_id
        self.cert_id = settings.ebay_cert_id
        self.env = settings.ebay_env

    def fetch(self, game_name: str, lookback_days: int) -> list[RawListing]:
        if not self.app_id or not self.cert_id:
            log.warning("ebay.skip", reason="credentials not configured", game=game_name)
            return []

        # TODO: implement real call. Sketch:
        #   1. POST https://api.ebay.com/identity/v1/oauth2/token to get an
        #      application access token (cache for ~2h).
        #   2. GET /buy/marketplace_insights/v1_beta/item_sales/search
        #      ?q={game_name}+nintendo+64&filter=...&limit=200
        #   3. Map each item to RawListing(source=Source.EBAY, ...).
        log.info("ebay.fetch.stub", game=game_name, lookback_days=lookback_days)
        return []

    @staticmethod
    def _make_listing(item: dict) -> RawListing:
        # Helper kept for when the real fetch is wired up.
        return RawListing(
            source=Source.EBAY,
            source_id=item["itemId"],
            title_text=item.get("title", ""),
            description=item.get("shortDescription"),
            url=item.get("itemWebUrl"),
            price_cents=int(float(item["price"]["value"]) * 100),
            currency=item["price"].get("currency", "USD"),
            sold_at=None,
            raw=item,
        )
