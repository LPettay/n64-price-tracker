"""Summarizer agent: writes the daily plain-English digest."""

from __future__ import annotations

from pydantic import BaseModel, Field

from n64_tracker.agents.aggregator import Drift
from n64_tracker.agents.ollama import chat_json

SYSTEM = """You write a short daily digest for a retro game shop owner.

Tone: practical, concrete, no hype. Group items as:
  - "Movers"        — drift items where eBay sold median diverges from
                      PriceCharting by more than the threshold.
  - "Review queue"  — count of low-confidence listings awaiting human review.
  - "Notes"         — anything else worth flagging (suspected fakes, low
                      sample sizes, missing data).

Return JSON: { "markdown": "<the digest body, github-flavored markdown>" }
Keep it under 400 words."""


class Digest(BaseModel):
    markdown: str = Field(default="")


def summarize(
    drifts: list[tuple[Drift, str]],  # (drift, game_name)
    review_queue_size: int,
    extra_notes: list[str],
) -> str:
    drift_lines = [
        f"- {name} [{d.condition.value}]: eBay median ${d.ebay_median_cents/100:.2f} vs "
        f"PriceCharting ${d.pricecharting_cents/100:.2f} "
        f"({d.delta_fraction*100:+.1f}%)"
        for d, name in drifts
    ]
    user = (
        f"Drift items ({len(drifts)}):\n"
        + ("\n".join(drift_lines) if drift_lines else "(none)")
        + f"\n\nReview queue size: {review_queue_size}"
        + ("\n\nNotes:\n" + "\n".join(f"- {n}" for n in extra_notes) if extra_notes else "")
    )
    result = chat_json(SYSTEM, user, Digest)
    if result is None or not result.markdown:
        return _fallback_digest(drift_lines, review_queue_size, extra_notes)
    return result.markdown


def _fallback_digest(
    drift_lines: list[str], review_queue_size: int, extra_notes: list[str]
) -> str:
    parts = ["# Daily digest", "", "## Movers"]
    parts.extend(drift_lines or ["- (none)"])
    parts += ["", f"## Review queue", f"{review_queue_size} listings awaiting review."]
    if extra_notes:
        parts += ["", "## Notes", *(f"- {n}" for n in extra_notes)]
    return "\n".join(parts)
