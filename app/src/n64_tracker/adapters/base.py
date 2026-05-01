from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from n64_tracker.db import Condition, Source


@dataclass
class RawListing:
    """A listing as pulled from a source, before classification."""

    source: Source
    source_id: str
    title_text: str
    description: str | None
    url: str | None
    price_cents: int
    currency: str
    sold_at: datetime | None
    raw: dict


@dataclass
class QuotedPrice:
    """A reference price from a source that publishes them directly (e.g. PriceCharting)."""

    source: Source
    condition: Condition
    price_cents: int
    captured_at: datetime


class ListingSource(ABC):
    """A source that yields individual listings (e.g. eBay sold)."""

    name: str

    @abstractmethod
    def fetch(self, game_name: str, lookback_days: int) -> list[RawListing]:
        ...


class QuoteSource(ABC):
    """A source that publishes a single reference price per (game, condition)."""

    name: str

    @abstractmethod
    def fetch(self, game_name: str, pricecharting_id: str | None) -> list[QuotedPrice]:
        ...
