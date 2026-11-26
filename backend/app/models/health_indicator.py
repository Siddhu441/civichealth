from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.provenance import ProvenanceMixin, RegionMixin


class HealthIndicator(ProvenanceMixin, RegionMixin, Base):
    __tablename__ = "health_indicators"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_key", name="uq_health_indicators_dataset_record"),
        Index("ix_indicator_code_region", "indicator_code", "region_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    indicator_code: Mapped[str] = mapped_column(String(50), nullable=False)
    indicator_name: Mapped[str] = mapped_column(String(300), nullable=False)
    population_group: Mapped[str] = mapped_column(String(50), nullable=False, default="All")
    reporting_period: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
