from datetime import datetime

from n64_tracker.agents.aggregator import detect_drift, snapshot_listings
from n64_tracker.db import Condition, Listing, PriceSnapshot, Source


def _l(price: int, source: Source, condition: Condition) -> Listing:
    return Listing(
        game_id=1,
        source=source.value,
        source_id=f"x-{price}",
        title_text="t",
        description=None,
        url=None,
        price_cents=price,
        currency="USD",
        condition=condition,
        classifier_confidence=0.9,
        flagged_for_review=False,
        observed_at=datetime.utcnow(),
        raw={},
    )


def test_snapshot_groups_by_condition_and_source():
    listings = [
        _l(5000, Source.EBAY, Condition.LOOSE),
        _l(6000, Source.EBAY, Condition.LOOSE),
        _l(7000, Source.EBAY, Condition.LOOSE),
        _l(12000, Source.EBAY, Condition.CIB),
    ]
    snaps = snapshot_listings(1, listings, datetime.utcnow())
    by_cond = {s.condition: s for s in snaps}
    assert by_cond[Condition.LOOSE].median_cents == 6000
    assert by_cond[Condition.LOOSE].sample_count == 3
    assert by_cond[Condition.CIB].median_cents == 12000


def test_drift_detected_when_over_threshold():
    snaps = [
        PriceSnapshot(game_id=1, source=Source.EBAY.value, condition=Condition.CIB,
                      median_cents=8000, sample_count=5, captured_at=datetime.utcnow()),
        PriceSnapshot(game_id=1, source=Source.PRICECHARTING.value, condition=Condition.CIB,
                      median_cents=10000, sample_count=1, captured_at=datetime.utcnow()),
    ]
    drifts = detect_drift(snaps, threshold=0.15)
    assert len(drifts) == 1
    assert drifts[0].delta_fraction < 0  # eBay below PriceCharting


def test_no_drift_when_under_threshold():
    snaps = [
        PriceSnapshot(game_id=1, source=Source.EBAY.value, condition=Condition.CIB,
                      median_cents=9500, sample_count=5, captured_at=datetime.utcnow()),
        PriceSnapshot(game_id=1, source=Source.PRICECHARTING.value, condition=Condition.CIB,
                      median_cents=10000, sample_count=1, captured_at=datetime.utcnow()),
    ]
    assert detect_drift(snaps, threshold=0.15) == []
