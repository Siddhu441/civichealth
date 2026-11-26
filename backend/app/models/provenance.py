"""Shared provenance columns for every fact table loaded from a government source."""
from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from app.db.base import TimestampMixin


class ProvenanceMixin(TimestampMixin):
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"), nullable=False, index=True)
    # SHA-256 of the configured natural-key fields; unique per dataset -> idempotent upserts
    record_key: Mapped[str] = mapped_column(String(64), nullable=False)
    # SHA-256 of the canonical values; used to detect changed records
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # Human-readable pointer back to the source row (e.g. "row 5 / Sl. No. 4 / State/UT=Bihar")
    source_record_ref: Mapped[str | None] = mapped_column(String(500))
    # Original source values exactly as received, for auditability
    raw_record: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    first_ingestion_job_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_jobs.id", ondelete="SET NULL"))
    last_ingestion_job_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_jobs.id", ondelete="SET NULL"))

    @declared_attr
    def dataset(cls):
        return relationship("Dataset", lazy="joined")


class RegionMixin:
    region_id: Mapped[int] = mapped_column(ForeignKey("regions.id", ondelete="RESTRICT"), nullable=False, index=True)

    @declared_attr
    def region(cls):
        return relationship("Region", lazy="joined")
