"""FastAPI app + embedded scheduler.

Routes are intentionally minimal — enough to render the index, a per-game
detail page, and the review queue. The scheduler kicks `run_daily` at the
configured hour each day.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import structlog
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select

from n64_tracker.config import settings
from n64_tracker.db import (
    DailyDigest,
    Game,
    Listing,
    PriceSnapshot,
    SessionLocal,
    init_schema,
)
from n64_tracker.pipeline import run_daily

log = structlog.get_logger()

BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_schema()
    scheduler.add_job(
        run_daily,
        trigger=CronTrigger(hour=settings.daily_run_hour, minute=0),
        id="daily_pipeline",
        replace_existing=True,
        max_instances=1,
        misfire_grace_time=3600,
    )
    scheduler.start()
    log.info("scheduler.started", hour=settings.daily_run_hour)
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="n64-price-tracker", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    with SessionLocal() as db:
        games = list(db.scalars(select(Game).order_by(Game.name)))
        latest_digest = db.scalars(
            select(DailyDigest).order_by(desc(DailyDigest.captured_at)).limit(1)
        ).first()
        review_count = db.execute(
            select(Listing.id).where(Listing.flagged_for_review.is_(True))
        ).all()
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "games": games,
            "digest": latest_digest,
            "review_count": len(review_count),
        },
    )


@app.get("/games/{slug}", response_class=HTMLResponse)
def game_detail(request: Request, slug: str) -> HTMLResponse:
    with SessionLocal() as db:
        game = db.scalars(select(Game).where(Game.slug == slug)).first()
        if not game:
            raise HTTPException(404, "game not found")
        snapshots = list(
            db.scalars(
                select(PriceSnapshot)
                .where(PriceSnapshot.game_id == game.id)
                .order_by(desc(PriceSnapshot.captured_at))
                .limit(180)
            )
        )
        listings = list(
            db.scalars(
                select(Listing)
                .where(Listing.game_id == game.id)
                .order_by(desc(Listing.observed_at))
                .limit(50)
            )
        )
    return templates.TemplateResponse(
        "game.html",
        {
            "request": request,
            "game": game,
            "snapshots": snapshots,
            "listings": listings,
        },
    )


@app.get("/review", response_class=HTMLResponse)
def review_queue(request: Request) -> HTMLResponse:
    with SessionLocal() as db:
        listings = list(
            db.scalars(
                select(Listing)
                .where(Listing.flagged_for_review.is_(True))
                .order_by(desc(Listing.observed_at))
                .limit(100)
            )
        )
    return templates.TemplateResponse(
        "review.html", {"request": request, "listings": listings}
    )


@app.post("/run-now")
def run_now() -> dict[str, str]:
    """Manually trigger the daily pipeline. Mostly useful for testing."""
    started = datetime.utcnow().isoformat()
    scheduler.add_job(run_daily, id=f"manual-{started}", max_instances=1)
    return {"queued_at": started}
