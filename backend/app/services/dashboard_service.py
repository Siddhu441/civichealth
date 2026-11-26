"""Dashboard KPIs - every figure is computed from loaded records; missing data is reported as None."""
from __future__ import annotations

from sqlalchemy import func, select, union
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    Alert,
    BudgetAllocation,
    Dataset,
    Expenditure,
    FacilityStatistic,
    HealthFacility,
    HealthIndicator,
    Region,
)
from app.services.anomaly_detection import ACTIVE_STATUSES
from app.services.fund_analytics import FundFilters, fund_summary
from app.services.health_analytics import facility_summary
from app.utils.regions import NATIONAL_CODE


def _covered_regions(db: Session) -> int:
    ids = union(*[select(m.region_id) for m in (BudgetAllocation, Expenditure, FacilityStatistic,
                                                HealthIndicator, HealthFacility)]).subquery()
    return db.scalar(select(func.count(func.distinct(Region.id))).join(ids, ids.c.region_id == Region.id)
                     .where(Region.code != NATIONAL_CODE)) or 0


def _facility_kpi(db: Session) -> dict:
    individual = db.scalar(select(func.count(HealthFacility.id))) or 0
    summary = [s for s in facility_summary(db) if s["metric"] == "count" and s["area"] == "total"]
    by_dataset: dict[int, dict] = {}
    for s in summary:
        d = by_dataset.setdefault(s["dataset_id"], {"dataset_id": s["dataset_id"], "dataset_name": s["dataset_name"],
                                                    "reporting_period": s["reporting_period"], "types": [], "total": 0.0})
        d["types"].append({"facility_type": s["facility_type"], "count": s["total"]})
        d["total"] += s["total"] or 0
    # Facility-count datasets overlap (e.g. NHP hospital counts include PHCs in some States),
    # so they are shown side by side and never summed together.
    return {"individual_facility_records": individual, "aggregate_by_dataset": list(by_dataset.values())}


def dashboard_summary(db: Session, financial_year: str | None = None) -> dict:
    funds = fund_summary(db, FundFilters(financial_year=financial_year, include_partial=False))
    active = (select(Alert.severity, func.count(Alert.id)).where(Alert.status.in_(ACTIVE_STATUSES))
              .group_by(Alert.severity))
    alerts_by_sev = {sev: n for sev, n in db.execute(active)}
    last = db.execute(select(Dataset.name, Dataset.last_successful_sync_at)
                      .where(Dataset.last_successful_sync_at.is_not(None))
                      .order_by(Dataset.last_successful_sync_at.desc()).limit(1)).first()
    datasets_total = db.scalar(select(func.count(Dataset.id))) or 0
    datasets_synced = db.scalar(select(func.count(Dataset.id)).where(Dataset.last_successful_sync_at.is_not(None))) or 0
    sample = db.scalar(select(func.count(Dataset.id)).where(Dataset.is_sample.is_(True),
                                                            Dataset.last_successful_sync_at.is_not(None))) or 0
    return {
        "financial_year": financial_year,
        "total_allocation_crore": funds["matched_allocation_crore"],
        "total_expenditure_crore": funds["matched_expenditure_crore"],
        "unspent_crore": funds["unspent_crore"],
        "utilization_pct": funds["utilization_pct"],
        "comparable_pairs": funds["comparable_pairs"],
        "fund_notes": funds["notes"],
        "fund_by_year": funds["by_year"],
        "regions_covered": _covered_regions(db),
        "facilities": _facility_kpi(db),
        "active_alerts": sum(alerts_by_sev.values()),
        "active_alerts_by_severity": alerts_by_sev,
        "latest_sync": {"dataset_name": last[0], "at": last[1]} if last else None,
        "datasets_total": datasets_total,
        "datasets_synced": datasets_synced,
        "api_key_configured": get_settings().api_key_configured,
        "contains_sample_data": sample > 0,
    }
