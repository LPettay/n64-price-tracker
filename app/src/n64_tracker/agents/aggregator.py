"""Aggregator: turn classified listings into per-(game, condition, source) snapshots.

Pure-Python statistics, no LLM in this step. The agent layer comes back in
the summarizer, which writes prose about what these snapshots mean.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from statistics import median

from n64_tracker.db import Condition, Listing, PriceSnapshot, Source


@dataclass
class Drift:
    game_id: int
    condition: Condition
    ebay_median_cents: int
    pricecharting_cents: int
    delta_fraction: float


def snapshot_listings(
    game_id: int,
    listings: list[Listing],
    captured_at: datetime,
) -> list[PriceSnapshot]:
    """One snapshot per (condition, source) bucket with at least one listing."""
    buckets: dict[tuple[Condition, Source], list[int]] = {}
    for li in listings:
        if li.flagged_for_review:
            continue
        buckets.setdefault((li.condition, Source(li.source)), []).append(li.price_cents)

    out: list[PriceSnapshot] = []
    for (condition, source), prices in buckets.items():
        out.append(
            PriceSnapshot(
                game_id=game_id,
                source=source,
                condition=condition,
                median_cents=int(median(prices)),
                sample_count=len(prices),
                captured_at=captured_at,
            )
        )
    return out


def detect_drift(
    snapshots: list[PriceSnapshot],
    threshold: float,
) -> list[Drift]:
    """Compare eBay median vs PriceCharting per condition; flag divergence."""
    by_key: dict[tuple[int, Condition, Source], PriceSnapshot] = {
        (s.game_id, s.condition, Source(s.source)): s for s in snapshots
    }
    out: list[Drift] = []
    games = {s.game_id for s in snapshots}
    for game_id in games:
        for condition in Condition:
            ebay = by_key.get((game_id, condition, Source.EBAY))
            pc = by_key.get((game_id, condition, Source.PRICECHARTING))
            if not ebay or not pc or not ebay.median_cents or not pc.median_cents:
                continue
            delta = (ebay.median_cents - pc.median_cents) / pc.median_cents
            if abs(delta) >= threshold:
                out.append(
                    Drift(
                        game_id=game_id,
                        condition=condition,
                        ebay_median_cents=ebay.median_cents,
                        pricecharting_cents=pc.median_cents,
                        delta_fraction=delta,
                    )
                )
    return out
