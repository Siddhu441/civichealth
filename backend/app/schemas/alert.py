from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

AlertStatus = Literal["open", "acknowledged", "under_review", "resolved", "dismissed"]


class AlertOut(ORMModel):
    id: int
    rule_code: str
    alert_type: str
    severity: str
    region_code: str | None = None
    region_name: str | None = None
    scheme: str | None
    financial_year: str | None
    reporting_period: str | None
    title: str
    explanation: str
    recommended_action: str
    metric_value: float | None
    threshold_value: float | None
    source_records: list[dict[str, Any]]
    status: str
    first_detected_at: datetime
    last_detected_at: datetime
    reviewed_at: datetime | None
    resolution_note: str | None


class AlertUpdate(BaseModel):
    status: AlertStatus
    note: str | None = Field(default=None, max_length=2000)
