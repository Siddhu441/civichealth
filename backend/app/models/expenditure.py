from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.provenance import ProvenanceMixin, RegionMixin


class Expenditure(ProvenanceMixin, RegionMixin, Base):
    """Reported actual expenditure (or release), normalized to INR crore."""

    __tablename__ = "expenditures"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_key", name="uq_expenditures_dataset_record"),
        Index("ix_expenditure_group_fy", "comparability_group", "financial_year"),
        Index("ix_expenditure_region_fy", "region_id", "financial_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme: Mapped[str] = mapped_column(String(200), nullable=False)
    expenditure_category: Mapped[str] = mapped_column(String(100), nullable=False)
    financial_year: Mapped[str] = mapped_column(String(9), nullable=False)
    reporting_period: Mapped[str] = mapped_column(String(50), nullable=False)
    is_partial_period: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    comparability_group: Mapped[str | None] = mapped_column(String(100))
    amount_crore: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    original_value: Mapped[str | None] = mapped_column(String(64))
    original_unit: Mapped[str | None] = mapped_column(String(30))
