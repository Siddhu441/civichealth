from __future__ import annotations

from decimal import Decimal

from sqlalchemy import JSON, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.provenance import ProvenanceMixin, RegionMixin


class HealthFacility(ProvenanceMixin, RegionMixin, Base):
    """An individual facility (from facility directory datasets)."""

    __tablename__ = "health_facilities"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_key", name="uq_health_facilities_dataset_record"),
        Index("ix_facility_region_type", "region_id", "facility_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_code: Mapped[str | None] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    facility_type: Mapped[str | None] = mapped_column(String(150))
    ownership: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(150))
    address: Mapped[str | None] = mapped_column(String(1000))
    pincode: Mapped[str | None] = mapped_column(String(10))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    services: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    infrastructure: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class FacilityStatistic(ProvenanceMixin, RegionMixin, Base):
    """Aggregate facility counts / bed counts per region (e.g. Rural Health Statistics, NHP)."""

    __tablename__ = "facility_statistics"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_key", name="uq_facility_statistics_dataset_record"),
        Index("ix_facstat_region_type", "region_id", "facility_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    facility_type: Mapped[str] = mapped_column(String(150), nullable=False)  # "Primary Health Centre", ...
    metric: Mapped[str] = mapped_column(String(30), nullable=False)  # "count" | "beds"
    area: Mapped[str] = mapped_column(String(20), nullable=False, default="total")  # rural | urban | total
    reporting_period: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
