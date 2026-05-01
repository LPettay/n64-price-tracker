"""Daily pipeline orchestrator.

Pulls from each adapter, classifies new listings, snapshots aggregates,
detects drift, writes the daily digest. Idempotent per-listing via the
`(source, source_id)` unique constraint.
"""

from __future__ import annotations

from datetime import datetime

import structlog
from sqlalchemy import select

from n64_tracker.adapters.base import RawListing
from n64_tracker.adapters.ebay import EbaySoldAdapter
from n64_tracker.adapters.pricecharting import PriceChartingAdapter
from n64_tracker.agents import classifier, summarizer
from n64_tracker.agents.aggregator import detect_drift, snapshot_listings
from n64_tracker.config import settings
from n64_tracker.db import (
    DailyDigest,
    Game,
    Listing,
    PriceSnapshot,
    SessionLocal,
    Source,
)

log = structlog.get_logger()


def run_daily() -> None:
    started = datetime.utcnow()
    log.info("pipeline.start", at=started.isoformat())

    ebay = EbaySoldAdapter()
    pc = PriceChartingAdapter()

    drifts_with_names: list = []
    review_count = 0
    notes: list[str] = []

    with SessionLocal() as db:
        games = list(db.scalars(select(Game)))
        if not games:
            log.warning("pipeline.no_games")
            notes.append("No games in catalog yet — run `n64-tracker seed` to load defaults.")

        for game in games:
            new_listings = _ingest_ebay(db, game, ebay)
            review_count += sum(1 for li in new_listings if li.flagged_for_review)

            pc_listings = _ingest_pricecharting(db, game, pc)

            db.flush()
            recent = list(
                db.scalars(
                    select(Listing).where(
                        Listing.game_id == game.id,
                        Listing.observed_at >= started.replace(hour=0, minute=0, second=0),
                    )
                )
            )
            snaps = snapshot_listings(game.id, recent + pc_listings, started)
            db.add_all(snaps)
            db.flush()

            drifts = detect_drift(snaps, settings.drift_threshold)
            drifts_with_names.extend((d, game.name) for d in drifts)

        digest_md = summarizer.summarize(drifts_with_names, review_count, notes)
        db.add(DailyDigest(captured_at=started, body_markdown=digest_md))
        db.commit()

    log.info(
        "pipeline.done",
        drifts=len(drifts_with_names),
        review_queue=review_count,
        elapsed=(datetime.utcnow() - started).total_seconds(),
    )


def _ingest_ebay(db, game: Game, adapter: EbaySoldAdapter) -> list[Listing]:
    raw = adapter.fetch(game.name, settings.ebay_lookback_days)
    out: list[Listing] = []
    for r in raw:
        if _exists(db, r):
            continue
        cls, flag = classifier.classify(r)
        li = Listing(
            game_id=game.id,
            source=Source.EBAY,
            source_id=r.source_id,
            title_text=r.title_text,
            description=r.description,
            url=r.url,
            price_cents=r.price_cents,
            currency=r.currency,
            condition=cls.condition,
            classifier_confidence=cls.confidence,
            classifier_notes=cls.notes,
            flagged_for_review=flag,
            sold_at=r.sold_at,
            observed_at=datetime.utcnow(),
            raw=r.raw,
        )
        db.add(li)
        out.append(li)
    return out


def _ingest_pricecharting(db, game: Game, adapter: PriceChartingAdapter) -> list[Listing]:
    """PriceCharting returns quoted prices, not real listings — we fold them
    into the same Listing table with `source=PRICECHARTING` so the snapshot
    code can treat both uniformly."""
    quotes = adapter.fetch(game.name, game.pricecharting_id)
    out: list[Listing] = []
    now = datetime.utcnow()
    for q in quotes:
        synthetic_id = f"{game.id}:{q.condition.value}:{now.date().isoformat()}"
        li = Listing(
            game_id=game.id,
            source=Source.PRICECHARTING,
            source_id=synthetic_id,
            title_text=f"{game.name} ({q.condition.value}) — PriceCharting quote",
            description=None,
            url=None,
            price_cents=q.price_cents,
            currency="USD",
            condition=q.condition,
            classifier_confidence=1.0,
            classifier_notes="quoted",
            flagged_for_review=False,
            sold_at=None,
            observed_at=now,
            raw={},
        )
        if _exists(db, _RawShim(Source.PRICECHARTING, synthetic_id)):
            continue
        db.add(li)
        out.append(li)
    return out


class _RawShim:
    def __init__(self, source: Source, source_id: str) -> None:
        self.source = source
        self.source_id = source_id


def _exists(db, r) -> bool:
    return db.execute(
        select(Listing.id).where(
            Listing.source == r.source, Listing.source_id == r.source_id
        )
    ).first() is not None
