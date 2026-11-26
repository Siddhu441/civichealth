"""CSV / Excel exports. Every exported row carries its source dataset, resource ID and record reference."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alert, Dataset, IngestionJob
from app.services.fund_analytics import FundFilters, allocation_frame, clean_value, expenditure_frame, fund_pairs
from app.services.health_analytics import facility_statistics, indicator_values, list_facilities, list_indicators

REPORT_KINDS = {
    "fund_utilization": "Allocation vs expenditure (comparable pairs) with utilization",
    "allocations": "Reported allocations / approvals",
    "expenditures": "Reported expenditures",
    "facility_statistics": "Facility and bed counts by State/UT",
    "facilities": "Individual health facilities",
    "health_indicators": "Health indicator values by State/UT",
    "alerts": "Anomaly and data-quality alerts",
    "datasets": "Dataset catalog with synchronization status",
}
MAX_EXPORT_ROWS = 200_000


class ReportError(ValueError):
    pass


def _fund_utilization(db: Session, f: FundFilters) -> pd.DataFrame:
    df = fund_pairs(db, f).pairs
    if df.empty:
        return df
    df = df.assign(flags=df["flags"].map(lambda v: ", ".join(v) if isinstance(v, list) else ""))
    cols = ["region_name", "region_code", "scheme", "financial_year", "reporting_period", "is_partial_period",
            "allocation_category", "allocated_crore", "expenditure_category", "spent_crore", "unspent_crore",
            "utilization_pct", "flags", "comparability_group", "allocation_dataset", "allocation_resource_id",
            "allocation_source_ref", "expenditure_dataset", "expenditure_resource_id", "expenditure_source_ref"]
    return df[[c for c in cols if c in df.columns]]


def build_frame(db: Session, kind: str, params: dict[str, Any]) -> pd.DataFrame:
    f = FundFilters(financial_year=params.get("financial_year"), region_code=params.get("region_code"),
                    scheme=params.get("scheme"), include_partial=params.get("include_partial", True))
    if kind == "fund_utilization":
        return _fund_utilization(db, f)
    if kind == "allocations":
        return allocation_frame(db, f)
    if kind == "expenditures":
        return expenditure_frame(db, f)
    if kind == "facility_statistics":
        return pd.DataFrame(facility_statistics(db, region_code=params.get("region_code")))
    if kind == "facilities":
        _, rows = list_facilities(db, params.get("region_code"), None, None, MAX_EXPORT_ROWS, 0)
        return pd.DataFrame(rows).assign(services=lambda d: d["services"].map(", ".join)) if rows else pd.DataFrame()
    if kind == "health_indicators":
        frames = [pd.DataFrame(indicator_values(db, code))
                  for code in sorted({i["indicator_code"] for i in list_indicators(db)})]
        df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        if len(df) and params.get("region_code"):
            df = df[df["region_code"] == params["region_code"]]
        return df
    if kind == "alerts":
        q = select(Alert).order_by(Alert.last_detected_at.desc())
        if params.get("status"):
            q = q.where(Alert.status == params["status"])
        return pd.DataFrame([{
            "id": a.id, "rule_code": a.rule_code, "severity": a.severity, "status": a.status,
            "region": a.region.name if a.region else None, "scheme": a.scheme, "financial_year": a.financial_year,
            "reporting_period": a.reporting_period, "title": a.title, "explanation": a.explanation,
            "recommended_action": a.recommended_action, "metric_value": a.metric_value,
            "threshold_value": a.threshold_value,
            "source_records": "; ".join(f"{s.get('dataset') or s.get('table')}: {s.get('record_ref') or s.get('id')}"
                                        for s in a.source_records or []),
            "first_detected_at": a.first_detected_at, "last_detected_at": a.last_detected_at,
        } for a in db.scalars(q)])
    if kind == "datasets":
        return pd.DataFrame([{
            "name": d.name, "category": d.category, "resource_id": d.resource_id, "source_url": d.source_url,
            "publisher": d.publisher, "reporting_period": d.reporting_period, "api_status": d.api_status,
            "sync_status": d.sync_status, "last_successful_sync_at": d.last_successful_sync_at,
            "known_limitations": d.known_limitations, "is_sample": d.is_sample,
        } for d in db.scalars(select(Dataset).order_by(Dataset.category, Dataset.name))])
    raise ReportError(f"Unknown report '{kind}'. Available: {', '.join(REPORT_KINDS)}")


def _attribution(db: Session, kind: str, params: dict[str, Any], rows: int) -> pd.DataFrame:
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        ("Report", REPORT_KINDS[kind]),
        ("Generated", generated),
        ("Filters", ", ".join(f"{k}={v}" for k, v in params.items() if v not in (None, "")) or "none"),
        ("Rows", rows),
        ("Amounts", "INR crore (converted from source units; original values kept in raw records)"),
        ("Source", "Open Government Data (OGD) Platform India - https://data.gov.in (Government Open Data "
                   "License - India). Per-row dataset and record references are included."),
        ("Note", "Comparisons are descriptive. Alerts are data signals for verification, not findings of wrongdoing."),
    ]
    sample = db.scalar(select(Dataset.id).where(Dataset.is_sample.is_(True),
                                                Dataset.last_successful_sync_at.is_not(None)).limit(1))
    if sample:
        lines.append(("WARNING", "This database contains SAMPLE (non-government) development data."))
    last_jobs = db.execute(select(Dataset.name, IngestionJob.completed_at)
                           .join(IngestionJob, IngestionJob.dataset_id == Dataset.id)
                           .where(IngestionJob.status.in_(["success", "partial", "unchanged"]))
                           .order_by(IngestionJob.completed_at.desc()).limit(10)).all()
    for name, at in last_jobs:
        lines.append(("Last synced", f"{name} - {at:%Y-%m-%d %H:%M} UTC"))
    return pd.DataFrame(lines, columns=["Field", "Value"])


def export_report(db: Session, kind: str, fmt: str, params: dict[str, Any]) -> tuple[bytes, str, str]:
    if kind not in REPORT_KINDS:
        raise ReportError(f"Unknown report '{kind}'. Available: {', '.join(REPORT_KINDS)}")
    df = build_frame(db, kind, params)
    df = df.map(clean_value) if len(df) else df
    if len(df) > MAX_EXPORT_ROWS:
        raise ReportError(f"Export too large ({len(df)} rows); narrow the filters")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    name = f"civichealth_{kind}_{stamp}"
    if fmt == "csv":
        return df.to_csv(index=False).encode("utf-8-sig"), f"{name}.csv", "text/csv; charset=utf-8"
    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            (df if len(df) else pd.DataFrame({"info": ["No records match the selected filters"]})) \
                .to_excel(xw, sheet_name="Data", index=False)
            _attribution(db, kind, params, len(df)).to_excel(xw, sheet_name="About", index=False)
        return (buf.getvalue(), f"{name}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    raise ReportError("format must be 'csv' or 'xlsx'")
