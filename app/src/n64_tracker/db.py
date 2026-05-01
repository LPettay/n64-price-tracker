from datetime import datetime
from enum import Enum

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy import create_engine

from n64_tracker.config import settings


class Source(str, Enum):
    EBAY = "ebay"
    PRICECHARTING = "pricecharting"


class Condition(str, Enum):
    LOOSE = "loose"
    CIB = "cib"
    SEALED = "sealed"
    BOX_ONLY = "box_only"
    MANUAL_ONLY = "manual_only"
    UNKNOWN = "unknown"


class Base(DeclarativeBase):
    pass


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    pricecharting_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    listings: Mapped[list["Listing"]] = relationship(back_populates="game")
    snapshots: Mapped[list["PriceSnapshot"]] = relationship(back_populates="game")


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        UniqueConstraint("source", "source_id", name="uq_source_listing"),
        Index("ix_listings_game_observed", "game_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    source: Mapped[Source] = mapped_column(String(32))
    source_id: Mapped[str] = mapped_column(String(100))

    title_text: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    condition: Mapped[Condition] = mapped_column(String(32), default=Condition.UNKNOWN)
    classifier_confidence: Mapped[float | None] = mapped_column(nullable=True)
    classifier_notes: Mapped[str | None] = mapped_column(String, nullable=True)
    flagged_for_review: Mapped[bool] = mapped_column(default=False)

    sold_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)

    game: Mapped[Game] = relationship(back_populates="listings")


class PriceSnapshot(Base):
    """Daily aggregate per (game, condition, source)."""

    __tablename__ = "price_snapshots"
    __table_args__ = (
        Index("ix_snapshots_game_captured", "game_id", "captured_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    source: Mapped[Source] = mapped_column(String(32))
    condition: Mapped[Condition] = mapped_column(String(32))

    median_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    game: Mapped[Game] = relationship(back_populates="snapshots")


class DailyDigest(Base):
    __tablename__ = "daily_digests"

    id: Mapped[int] = mapped_column(primary_key=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    body_markdown: Mapped[str] = mapped_column(String)


engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_schema() -> None:
    Base.metadata.create_all(engine)
