from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Dataset(TimestampMixin, Base):
    """A registered government data resource and its synchronization state."""

    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(500))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    resource_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Transform profile key (see app/etl/profiles.py) and its options (units, fixed year, scheme ...)
    profile: Mapped[str] = mapped_column(String(50), nullable=False)
    profile_options: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    comparability_group: Mapped[str | None] = mapped_column(String(100), index=True)

    available_fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    geographic_granularity: Mapped[str | None] = mapped_column(String(50))
    reporting_period: Mapped[str | None] = mapped_column(String(200))
    update_frequency: Mapped[str | None] = mapped_column(String(200))
    data_format: Mapped[str | None] = mapped_column(String(200))
    known_limitations: Mapped[str | None] = mapped_column(Text)
    # yes = verified working via a real API call; unverified = portal metadata says available but not yet tested;
    # no = file import only
    api_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unverified")
    api_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # --- synchronization state ---
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    refresh_interval_minutes: Mapped[int | None] = mapped_column(Integer)
    sync_status: Mapped[str] = mapped_column(String(20), nullable=False, default="never")
    last_sync_attempt_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_successful_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_content_hash: Mapped[str | None] = mapped_column(String(64))
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
