from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.permissions import read_access, require_analyst
from app.db.base import utcnow
from app.db.session import get_db
from app.models import Alert, Region, User
from app.schemas.alert import AlertOut, AlertUpdate
from app.schemas.common import Page
from app.services import anomaly_detection, audit_service

router = APIRouter(prefix="/alerts", tags=["alerts"])

_SEVERITY_ORDER = case({"high": 3, "medium": 2, "low": 1}, value=Alert.severity, else_=0)


def _out(a: Alert) -> AlertOut:
    out = AlertOut.model_validate(a)
    if a.region:
        out.region_code, out.region_name = a.region.code, a.region.name
    return out


@router.get("", response_model=Page[AlertOut], dependencies=[Depends(read_access)])
def list_alerts(status_filter: str | None = Query(None, alias="status"),
                severity: Literal["low", "medium", "high"] | None = None, rule_code: str | None = None,
                region_code: str | None = Query(None, max_length=8), financial_year: str | None = None,
                active_only: bool = False,
                sort: Literal["severity", "-severity", "detected", "-detected"] = "-severity",
                limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    q = select(Alert).outerjoin(Region, Region.id == Alert.region_id)
    if status_filter:
        q = q.where(Alert.status == status_filter)
    if active_only:
        q = q.where(Alert.status.in_(anomaly_detection.ACTIVE_STATUSES))
    if severity:
        q = q.where(Alert.severity == severity)
    if rule_code:
        q = q.where(Alert.rule_code == rule_code)
    if region_code:
        q = q.where(Region.code == region_code)
    if financial_year:
        q = q.where(Alert.financial_year == financial_year)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    order = {"severity": [_SEVERITY_ORDER.asc(), Alert.id], "-severity": [_SEVERITY_ORDER.desc(), Alert.id.desc()],
             "detected": [Alert.last_detected_at.asc()], "-detected": [Alert.last_detected_at.desc()]}[sort]
    rows = db.scalars(q.order_by(*order).limit(limit).offset(offset)).unique().all()
    return Page(items=[_out(a) for a in rows], total=total, limit=limit, offset=offset)


@router.get("/rules", dependencies=[Depends(read_access)])
def rules():
    """Rule catalogue and the thresholds currently in effect."""
    from app.core.config import get_settings

    s = get_settings()
    return [
        {"rule_code": "LOW_UTILIZATION", "description": "Utilization below threshold (full periods only by default)",
         "threshold": f"< {s.alert_low_utilization_pct}% (high severity < {s.alert_critical_low_utilization_pct}%)"},
        {"rule_code": "OVER_UTILIZATION", "description": "Expenditure greater than allocation",
         "threshold": f"> {s.alert_over_utilization_pct}%"},
        {"rule_code": "NEGATIVE_AMOUNT", "description": "Negative allocation or expenditure", "threshold": "< 0"},
        {"rule_code": "ZERO_ALLOCATION_WITH_EXPENDITURE", "description": "Expenditure against a zero allocation",
         "threshold": "allocation = 0 and expenditure > 0"},
        {"rule_code": "YOY_CHANGE", "description": "Change vs previous financial year (full-year figures)",
         "threshold": f"|change| >= {s.alert_yoy_change_pct}%"},
        {"rule_code": "CONFLICTING_RECORDS", "description": "Several comparable records for the same key",
         "threshold": "> 1 record"},
        {"rule_code": "MISSING_COUNTERPART", "description": "Allocation without expenditure or vice versa",
         "threshold": "one side missing"},
        {"rule_code": "MISSING_PERIOD", "description": "Region missing from a period most regions report",
         "threshold": ">= 50% of regions present"},
        {"rule_code": "INGESTION_REJECTIONS", "description": "Source rows rejected during validation",
         "threshold": "> 0 rejected rows"},
    ]


@router.get("/{alert_id}", response_model=AlertOut, dependencies=[Depends(read_access)])
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    return _out(a)


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert(alert_id: int, body: AlertUpdate, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(require_analyst)):
    """Acknowledge, review, resolve or dismiss an alert (analyst/admin)."""
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    if body.status in ("resolved", "dismissed") and not (body.note and body.note.strip()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A note is required to resolve or dismiss an alert")
    previous = a.status
    a.status = body.status
    a.reviewed_by_id, a.reviewed_at = user.id, utcnow()
    if body.note:
        a.resolution_note = body.note.strip()
    db.commit()
    audit_service.record(db, "alert.update", actor=user, resource_type="alert", resource_id=a.id,
                         details={"from": previous, "to": body.status},
                         ip_address=request.client.host if request.client else None)
    db.refresh(a)
    return _out(a)


@router.post("/recompute", dependencies=[Depends(require_analyst)])
def recompute(db: Session = Depends(get_db)):
    stats = anomaly_detection.run_detection(db)
    db.commit()
    return {"detail": "Anomaly detection completed", **stats}
