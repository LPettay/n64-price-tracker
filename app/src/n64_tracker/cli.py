"""CLI entry point.

  n64-tracker init   — create database schema
  n64-tracker seed   — load default catalog of N64 titles
  n64-tracker run    — execute the daily pipeline once
  n64-tracker pull-model — pre-pull the Ollama model
"""

from __future__ import annotations

import logging

import structlog
import typer
from sqlalchemy import select

from n64_tracker.agents.ollama import ensure_model
from n64_tracker.config import settings
from n64_tracker.db import Game, SessionLocal, init_schema
from n64_tracker.pipeline import run_daily
from n64_tracker.seed import DEFAULT_GAMES

logging.basicConfig(level=settings.log_level)
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
)

app = typer.Typer(no_args_is_help=True, add_completion=False)
log = structlog.get_logger()


@app.command()
def init() -> None:
    """Create database schema."""
    init_schema()
    typer.echo("schema ready")


@app.command()
def seed() -> None:
    """Load the default catalog of N64 titles (idempotent)."""
    with SessionLocal() as db:
        existing = {g.slug for g in db.scalars(select(Game))}
        added = 0
        for spec in DEFAULT_GAMES:
            if spec["slug"] in existing:
                continue
            db.add(Game(**spec))
            added += 1
        db.commit()
    typer.echo(f"seeded {added} new game(s)")


@app.command()
def run() -> None:
    """Execute the daily pipeline once."""
    run_daily()
    typer.echo("done")


@app.command("pull-model")
def pull_model() -> None:
    """Pre-pull the configured Ollama model."""
    ensure_model()
    typer.echo(f"model ready: {settings.ollama_model}")


if __name__ == "__main__":
    app()
