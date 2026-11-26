"""Health indicator, facility and expenditure-vs-outcome analytics.

Comparisons here are DESCRIPTIVE. A correlation across regions does not show that spending caused an
outcome: indicator definitions, reporting delays, population size and coverage all differ.
"""
from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Dataset, FacilityStatistic, HealthFacility, HealthIndicator, Region
from app.services.fund_analytics import FundFilters, clean_value, fund_pairs
from app.utils.regions import NATIONAL_CODE

MIN_POINTS_FOR_CORRELATION = 5

CAUSALITY_NOTE = ("Descriptive comparison only. Differences between regions reflect many factors (population, "
                  "baseline health, reporting quality, timing) and do not show that spending caused an outcome.")


def list_indicators(db: Session) -> list[dict]:
    q = (select(HealthIndicator.indicator_code, HealthIndicator.indicator_name, HealthIndicator.unit,
                HealthIndicator.population_group, HealthIndicator.reporting_period, Dataset.id, Dataset.name,
                Dataset.source_url, Dataset.known_limitations,
                func.count(HealthIndicator.id), func.count(HealthIndicator.value))
         .join(Dataset, Dataset.id == HealthIndicator.dataset_id)
         .group_by(HealthIndicator.indicator_code, HealthIndicator.indicator_name, HealthIndicator.unit,
                   HealthIndicator.population_group, HealthIndicator.reporting_period, Dataset.id, Dataset.name,
                   Dataset.source_url, Dataset.known_limitations)
         .order_by(HealthIndicator.indicator_code, HealthIndicator.population_group))
    return [{"indicator_code": c, "indicator_name": n, "unit": u, "population_group": g, "reporting_period": p,
             "dataset_id": did, "dataset_name": dn, "source_url": su, "limitations": lim,
             "regions_total": total, "regions_with_value": with_value, "regions_missing": total - with_value}
            for c, n, u, g, p, did, dn, su, lim, total, with_value in db.execute(q)]


def indicator_values(db: Session, indicator_code: str, population_group: str | None = None,
                     reporting_period: str | None = None, include_national: bool = True) -> list[dict]:
    q = (select(HealthIndicator, Region).join(Region, Region.id == HealthIndicator.region_id)
         .where(HealthIndicator.indicator_code == indicator_code))
    if population_group:
        q = q.where(HealthIndicator.population_group == population_group)
    if reporting_period:
        q = q.where(HealthIndicator.reporting_period == reporting_period)
    if not include_national:
        q = q.where(Region.code != NATIONAL_CODE)
    rows = db.execute(q.order_by(Region.name)).all()
    return [{"id": hi.id, "region_code": r.code, "region_name": r.name, "region_type": r.region_type,
             "indicator_code": hi.indicator_code, "indicator_name": hi.indicator_name,
             "population_group": hi.population_group, "reporting_period": hi.reporting_period,
             "value": None if hi.value is None else float(hi.value), "unit": hi.unit,
             "dataset_id": hi.dataset_id, "dataset_name": hi.dataset.name, "source_url": hi.dataset.source_url,
             "source_record_ref": hi.source_record_ref} for hi, r in rows]


def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def spending_vs_indicator(db: Session, indicator_code: str, population_group: str, financial_year: str,
                          reporting_period: str | None = None, comparability_group: str | None = None,
                          measure: str = "utilization_pct") -> dict:
    """Join regional fund figures for one financial year with one indicator, by region only."""
    indicators = indicator_values(db, indicator_code, population_group, reporting_period, include_national=False)
    pairs = fund_pairs(db, FundFilters(financial_year=financial_year, comparability_group=comparability_group,
                                       include_partial=False)).pairs
    fund_by_region: dict[str, dict] = {}
    if len(pairs):
        for r in pairs.to_dict(orient="records"):
            fund_by_region.setdefault(r["region_code"], r)

    points, missing_fund, missing_indicator = [], [], []
    for ind in indicators:
        fund = fund_by_region.get(ind["region_code"])
        x = clean_value(fund.get(measure)) if fund else None
        if ind["value"] is None:
            missing_indicator.append(ind["region_name"])
            continue
        if x is None:
            missing_fund.append(ind["region_name"])
            continue
        points.append({"region_code": ind["region_code"], "region_name": ind["region_name"], "x": float(x),
                       "y": ind["value"], "scheme": fund.get("scheme"),
                       "comparability_group": fund.get("comparability_group")})
    indicator_regions = {i["region_code"] for i in indicators}
    missing_indicator += [r.get("region_name") for c, r in fund_by_region.items() if c not in indicator_regions]

    r_value = pearson([p["x"] for p in points], [p["y"] for p in points]) \
        if len(points) >= MIN_POINTS_FOR_CORRELATION else None
    periods = sorted({i["reporting_period"] for i in indicators})
    caveats = [CAUSALITY_NOTE]
    if periods and any(financial_year not in p for p in periods):
        caveats.append(f"Indicator period ({', '.join(periods)}) differs from financial year {financial_year}; "
                       "outcomes may lag spending or pre-date it.")
    if len({p['comparability_group'] for p in points}) > 1:
        caveats.append("Points come from more than one fund source family.")
    if len(points) < MIN_POINTS_FOR_CORRELATION:
        caveats.append(f"Correlation not computed: fewer than {MIN_POINTS_FOR_CORRELATION} regions have both values.")
    return {
        "indicator_code": indicator_code, "population_group": population_group, "financial_year": financial_year,
        "measure": measure, "points": points, "n": len(points),
        "pearson_r": None if r_value is None else round(r_value, 3),
        "indicator_periods": periods,
        "regions_missing_fund_data": sorted(set(missing_fund)),
        "regions_missing_indicator": sorted({m for m in missing_indicator if m}),
        "caveats": caveats,
    }


def facility_statistics(db: Session, region_code: str | None = None, facility_type: str | None = None,
                        metric: str | None = None, area: str | None = None, dataset_id: int | None = None,
                        include_national: bool = False) -> list[dict]:
    q = select(FacilityStatistic, Region).join(Region, Region.id == FacilityStatistic.region_id)
    if region_code:
        q = q.where(Region.code == region_code)
    if facility_type:
        q = q.where(FacilityStatistic.facility_type == facility_type)
    if metric:
        q = q.where(FacilityStatistic.metric == metric)
    if area:
        q = q.where(FacilityStatistic.area == area)
    if dataset_id:
        q = q.where(FacilityStatistic.dataset_id == dataset_id)
    if not include_national:
        q = q.where(Region.code != NATIONAL_CODE)
    return [{"id": fs.id, "region_code": r.code, "region_name": r.name, "facility_type": fs.facility_type,
             "metric": fs.metric, "area": fs.area, "reporting_period": fs.reporting_period,
             "value": None if fs.value is None else float(fs.value), "dataset_id": fs.dataset_id,
             "dataset_name": fs.dataset.name, "source_url": fs.dataset.source_url,
             "source_record_ref": fs.source_record_ref}
            for fs, r in db.execute(q.order_by(Region.name, FacilityStatistic.facility_type))]


def facility_summary(db: Session) -> list[dict]:
    """Totals per (dataset, facility type, metric, area) across States/UTs (never summed across datasets)."""
    q = (select(Dataset.id, Dataset.name, FacilityStatistic.facility_type, FacilityStatistic.metric,
                FacilityStatistic.area, FacilityStatistic.reporting_period, func.sum(FacilityStatistic.value),
                func.count(FacilityStatistic.id), func.count(FacilityStatistic.value))
         .join(Dataset, Dataset.id == FacilityStatistic.dataset_id)
         .join(Region, Region.id == FacilityStatistic.region_id)
         .where(Region.code != NATIONAL_CODE)
         .group_by(Dataset.id, Dataset.name, FacilityStatistic.facility_type, FacilityStatistic.metric,
                   FacilityStatistic.area, FacilityStatistic.reporting_period)
         .order_by(Dataset.id, FacilityStatistic.facility_type))
    out = []
    for did, dname, ftype, metric, area, period, total, n, n_val in db.execute(q):
        out.append({"dataset_id": did, "dataset_name": dname, "facility_type": ftype, "metric": metric,
                    "area": area, "reporting_period": period,
                    "total": None if total is None else float(total if isinstance(total, Decimal) else Decimal(str(total))),
                    "regions": n, "regions_missing_value": n - n_val})
    return out


def list_facilities(db: Session, region_code: str | None, facility_type: str | None, search: str | None,
                    limit: int, offset: int) -> tuple[int, list[dict]]:
    q = select(HealthFacility, Region).join(Region, Region.id == HealthFacility.region_id)
    if region_code:
        q = q.where(Region.code == region_code)
    if facility_type:
        q = q.where(HealthFacility.facility_type == facility_type)
    if search:
        q = q.where(HealthFacility.name.ilike(f"%{search}%"))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(q.order_by(Region.name, HealthFacility.name).limit(limit).offset(offset)).all()
    return total, [{"id": f.id, "facility_code": f.facility_code, "name": f.name, "facility_type": f.facility_type,
                    "ownership": f.ownership, "region_code": r.code, "region_name": r.name, "district": f.district,
                    "address": f.address, "pincode": f.pincode,
                    "latitude": None if f.latitude is None else float(f.latitude),
                    "longitude": None if f.longitude is None else float(f.longitude),
                    "services": f.services or [], "dataset_name": f.dataset.name, "source_url": f.dataset.source_url,
                    "source_record_ref": f.source_record_ref} for f, r in rows]
