"""PriceCharting adapter.

Two modes, selected by `PRICECHARTING_MODE`:

  * `api`    — JSON API at https://www.pricecharting.com/api/product
               Requires a non-commercial API token; request from PriceCharting
               support.
  * `scrape` — public HTML pages at https://www.pricecharting.com/game/<slug>
               Honors a polite delay between requests. Will break if they
               restructure the page; switch to `api` for production.

Both modes return zero or more `QuotedPrice`s per game (loose / cib / sealed).
"""

from __future__ import annotations

from datetime import datetime

import httpx
import structlog
from bs4 import BeautifulSoup

from n64_tracker.adapters.base import QuotedPrice, QuoteSource
from n64_tracker.config import settings
from n64_tracker.db import Condition, Source

log = structlog.get_logger()

API_URL = "https://www.pricecharting.com/api/product"
SCRAPE_URL = "https://www.pricecharting.com/game/nintendo-64/{slug}"


class PriceChartingAdapter(QuoteSource):
    name = "pricecharting"

    def __init__(self) -> None:
        self.mode = settings.pricecharting_mode
        self.api_key = settings.pricecharting_api_key

    def fetch(self, game_name: str, pricecharting_id: str | None) -> list[QuotedPrice]:
        if self.mode == "api":
            return self._fetch_api(game_name, pricecharting_id)
        if self.mode == "scrape":
            return self._fetch_scrape(game_name, pricecharting_id)
        log.warning("pricecharting.unknown_mode", mode=self.mode)
        return []

    def _fetch_api(self, game_name: str, pricecharting_id: str | None) -> list[QuotedPrice]:
        if not self.api_key:
            log.warning("pricecharting.api.skip", reason="no api key", game=game_name)
            return []

        params: dict[str, str] = {"t": self.api_key}
        if pricecharting_id:
            params["id"] = pricecharting_id
        else:
            params["q"] = f"{game_name} nintendo 64"

        try:
            r = httpx.get(API_URL, params=params, timeout=15.0)
            r.raise_for_status()
            data = r.json()
        except Exception as e:  # noqa: BLE001
            log.error("pricecharting.api.error", game=game_name, err=str(e))
            return []

        now = datetime.utcnow()
        out: list[QuotedPrice] = []
        # PriceCharting returns prices in cents under keys like
        # `loose-price`, `cib-price`, `new-price`.
        for key, condition in (
            ("loose-price", Condition.LOOSE),
            ("cib-price", Condition.CIB),
            ("new-price", Condition.SEALED),
        ):
            cents = data.get(key)
            if cents is None:
                continue
            out.append(
                QuotedPrice(
                    source=Source.PRICECHARTING,
                    condition=condition,
                    price_cents=int(cents),
                    captured_at=now,
                )
            )
        return out

    def _fetch_scrape(self, game_name: str, pricecharting_id: str | None) -> list[QuotedPrice]:
        slug = pricecharting_id or _slugify(game_name)
        url = SCRAPE_URL.format(slug=slug)
        try:
            r = httpx.get(url, timeout=15.0, headers={"User-Agent": "n64-price-tracker/0.1"})
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            log.error("pricecharting.scrape.error", game=game_name, err=str(e))
            return []

        soup = BeautifulSoup(r.text, "lxml")
        now = datetime.utcnow()
        out: list[QuotedPrice] = []
        # The public game page surfaces prices in elements with id
        # `used_price`, `complete_price`, `new_price`. Check the rendered HTML
        # if this stops parsing.
        for el_id, condition in (
            ("used_price", Condition.LOOSE),
            ("complete_price", Condition.CIB),
            ("new_price", Condition.SEALED),
        ):
            el = soup.find(id=el_id)
            if not el:
                continue
            cents = _parse_dollar_text(el.get_text())
            if cents is None:
                continue
            out.append(
                QuotedPrice(
                    source=Source.PRICECHARTING,
                    condition=condition,
                    price_cents=cents,
                    captured_at=now,
                )
            )
        return out


def _slugify(name: str) -> str:
    return name.lower().replace(" ", "-").replace(":", "").replace("'", "")


def _parse_dollar_text(text: str) -> int | None:
    cleaned = text.strip().replace("$", "").replace(",", "")
    if not cleaned or cleaned == "-":
        return None
    try:
        return int(round(float(cleaned) * 100))
    except ValueError:
        return None
