"""Listing classifier agent.

Reads a raw eBay listing's title + description and emits a structured
condition tag with confidence. Low-confidence outputs are flagged for human
review — the UI surfaces these in a queue.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from n64_tracker.adapters.base import RawListing
from n64_tracker.agents.ollama import chat_json
from n64_tracker.db import Condition

SYSTEM = """You are a precise classifier of retro video game listings.

You will be given the title and description of an N64 game listing from
eBay. Return JSON with these fields:

  condition       one of: "loose", "cib", "sealed", "box_only",
                  "manual_only", "unknown".
                    - "loose"        cart only
                    - "cib"          complete in box (cart + box + manual)
                    - "sealed"       factory sealed / new
                    - "box_only"     box without cart
                    - "manual_only"  manual without cart
                    - "unknown"      cannot determine
  confidence      float 0.0 to 1.0
  authenticity    one of: "authentic", "suspected_repro", "unknown"
  notes           brief reasoning, under 200 chars

Be conservative: when in doubt, return "unknown" with a low confidence.
Do not include prose outside the JSON object."""


class Classification(BaseModel):
    condition: Condition = Field(default=Condition.UNKNOWN)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    authenticity: str = "unknown"
    notes: str = ""


REVIEW_THRESHOLD = 0.6


def classify(listing: RawListing) -> tuple[Classification, bool]:
    """Returns (classification, flag_for_review)."""
    user = (
        f"Title: {listing.title_text}\n\n"
        f"Description: {(listing.description or '')[:2000]}"
    )
    result = chat_json(SYSTEM, user, Classification)
    if result is None:
        return Classification(notes="parse_failed"), True
    flag = result.confidence < REVIEW_THRESHOLD or result.authenticity == "suspected_repro"
    return result, flag
