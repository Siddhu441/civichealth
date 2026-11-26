from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class DatasetOut(ORMModel):
    id: int
    slug: str
    name: str
    publisher: str | None
    source_url: str | None
    resource_id: str | None
    category: str
    profile: str
    comparability_group: str | None
    available_fields: list[Any]
    geographic_granularity: str | None
    reporting_period: str | None
    update_frequency: str | None
    data_format: str | None
    known_limitations: str | None
    api_status: str
    api_verified_at: datetime | None
    is_sample: bool
    is_enabled: bool
    refresh_interval_minutes: int | None
    sync_status: str
    last_sync_attempt_at: datetime | None
    last_successful_sync_at: datetime | None
    next_sync_at: datetime | None
    consecutive_failures: int
    source_updated_at: datetime | None


class DatasetAdminOut(DatasetOut):
    profile_options: dict[str, Any]
    last_error: str | None


class DatasetCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,99}$")
    name: str = Field(min_length=3, max_length=500)
    resource_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    publisher: str | None = None
    source_url: str | None = None
    category: str
    profile: str
    profile_options: dict[str, Any] = {}
    comparability_group: str | None = None
    geographic_granularity: str | None = None
    reporting_period: str | None = None
    update_frequency: str | None = None
    known_limitations: str | None = None
    refresh_interval_minutes: int | None = Field(default=None, ge=15, le=525600)
    is_enabled: bool = True


class DatasetUpdate(BaseModel):
    is_enabled: bool | None = None
    refresh_interval_minutes: int | None = Field(default=None, ge=15, le=525600)
    profile_options: dict[str, Any] | None = None
    comparability_group: str | None = None
    known_limitations: str | None = None


class SyncRequest(BaseModel):
    force: bool = Field(default=False, description="Re-process even if the source content is unchanged")


class SyncAccepted(BaseModel):
    detail: str
    dataset_id: int


class IngestionJobOut(ORMModel):
    id: int
    dataset_id: int
    dataset_name: str | None = None
    trigger: str
    source_type: str
    source_url: str | None
    source_filename: str | None
    status: str
    started_at: datetime
    completed_at: datetime | None
    records_fetched: int
    records_inserted: int
    records_updated: int
    records_unchanged: int
    records_skipped: int
    records_rejected: int
    http_status: int | None
    pages_fetched: int
    source_updated_at: datetime | None
    reporting_period: str | None
    warnings: list[str]
    error_summary: str | None
    response_metadata: dict[str, Any]


class RejectedRecordOut(ORMModel):
    id: int
    row_number: int | None
    reason: str
    raw_data: dict[str, Any]


class ResourceInspection(BaseModel):
    resource_id: str
    title: str | None
    organisation: Any
    org_type: str | None
    sector: Any
    fields: list[dict[str, Any]]
    total_records: int | None
    source_updated_at: datetime | None
    source_url: str
