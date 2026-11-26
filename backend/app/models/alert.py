from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow
from app.models.region import Region


class Alert(TimestampMixin, Base):
    """Rule-based data-quality / investigation signal. Never an accusation: see explanation + action."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Stable identity of (rule, subject) so re-running detection updates rather than duplicates
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    rule_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(30), nullable=False)  # utilization | data_quality | trend
    severity: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # low | medium | high
    region_id: Mapped[int | None] = mapped_column(ForeignKey("regions.id", ondelete="SET NULL"), index=True)
    scheme: Mapped[str | None] = mapped_column(String(200))
    financial_year: Mapped[str | None] = mapped_column(String(9))
    reporting_period: Mapped[str | None] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[float | None] = mapped_column(Float)
    threshold_value: Mapped[float | None] = mapped_column(Float)
    source_records: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    first_detected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolution_note: Mapped[str | None] = mapped_column(Text)

    region: Mapped[Region | None] = relationship(lazy="joined")
