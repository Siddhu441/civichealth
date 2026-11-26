from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.provenance import ProvenanceMixin, RegionMixin


class BudgetAllocation(ProvenanceMixin, RegionMixin, Base):
    """Approved/allocated amount. All amounts are normalized to INR crore; the original value is kept."""

    __tablename__ = "budget_allocations"
    __table_args__ = (
        UniqueConstraint("dataset_id", "record_key", name="uq_budget_allocations_dataset_record"),
        Index("ix_budget_alloc_group_fy", "comparability_group", "financial_year"),
        Index("ix_budget_alloc_region_fy", "region_id", "financial_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme: Mapped[str] = mapped_column(String(200), nullable=False)
    budget_category: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "SPIP approval", "central allocation"
    financial_year: Mapped[str] = mapped_column(String(9), nullable=False)  # "2023-24"
    reporting_period: Mapped[str] = mapped_column(String(50), nullable=False)  # "FY" | "up to Q2" ...
    is_partial_period: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    comparability_group: Mapped[str | None] = mapped_column(String(100))
    amount_crore: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    original_value: Mapped[str | None] = mapped_column(String(64))
    original_unit: Mapped[str | None] = mapped_column(String(30))
