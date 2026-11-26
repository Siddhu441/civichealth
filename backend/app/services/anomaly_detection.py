"""Transparent, rule-based anomaly detection over loaded fund data.

Each alert states the rule, the numbers that triggered it, the source records and a verification step.
Alerts are data-quality / investigation signals only - they never claim misuse, corruption or fraud.
Thresholds come from settings (ALERT_* environment variables) and are documented in docs/architecture.md.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.base import utcnow
from app.models import Alert, Region
from app.services.fund_analytics import FundFilters, allocation_frame, expenditure_frame, pair_allocations
from app.utils.parsing import stable_hash

logger = logging.getLogger(__name__)

DISCLAIMER = "This is an automated data signal for verification, not a finding of wrongdoing."
AUTO_NOTE = "[auto] Condition no longer present in the latest data."
ACTIVE_STATUSES = ("open", "acknowledged", "under_review")


@dataclass
class AlertCandidate:
    rule_code: str
    alert_type: str
    severity: str
    title: str
    explanation: str
    recommended_action: str
    region_code: str | None = None
    scheme: str | None = None
    financial_year: str | None = None
    reporting_period: str | None = None
    metric_value: float | None = None
    threshold_value: float | None = None
    source_records: list[dict[str, Any]] = field(default_factory=list)
    subject: tuple = ()

    @property
    def fingerprint(self) -> str:
        return stable_hash(self.rule_code, self.region_code, self.scheme, self.financial_year,
                           self.reporting_period, *self.subject)


def _src(table: str, rec_id: Any, dataset_id: Any, ref: Any, dataset: Any = None) -> dict:
    return {"table": table, "id": None if pd.isna(rec_id) else int(rec_id),
            "dataset_id": None if pd.isna(dataset_id) else int(dataset_id),
            "dataset": None if dataset is None or pd.isna(dataset) else str(dataset),
            "record_ref": None if ref is None or pd.isna(ref) else str(ref)}


def _pair_sources(r) -> list[dict]:
    out = []
    if not pd.isna(r.allocation_id):
        out.append(_src("budget_allocations", r.allocation_id, r.allocation_dataset_id, r.allocation_source_ref,
                        r.allocation_dataset))
    if not pd.isna(r.expenditure_id):
        out.append(_src("expenditures", r.expenditure_id, r.expenditure_dataset_id, r.expenditure_source_ref,
                        r.expenditure_dataset))
    return out


def _fmt(v: Any) -> str:
    return "n/a" if v is None or (isinstance(v, float) and v != v) else f"{float(v):,.2f}"


def evaluate(alloc: pd.DataFrame, exp: pd.DataFrame, settings: Settings) -> list[AlertCandidate]:
    """Run all rules over allocation/expenditure frames (pure: no DB access, unit tested)."""
    out: list[AlertCandidate] = []
    result = pair_allocations(alloc, exp)
    pairs = result.pairs

    # --- utilization rules (per comparable pair) ---
    for r in pairs.itertuples(index=False):
        base = dict(region_code=r.region_code, scheme=r.scheme, financial_year=r.financial_year,
                    reporting_period=r.reporting_period, source_records=_pair_sources(r),
                    subject=(r.comparability_group,))
        where = f"{r.region_name}, {r.scheme}, FY {r.financial_year} ({r.reporting_period})"
        figures = f"Allocated INR {_fmt(r.allocated_crore)} crore; reported expenditure INR {_fmt(r.spent_crore)} crore."
        partial = bool(r.is_partial_period)
        pct = None if r.utilization_pct is None or pd.isna(r.utilization_pct) else float(r.utilization_pct)
        flags = r.flags if isinstance(r.flags, list) else []

        if "negative_amount" in flags:
            out.append(AlertCandidate(
                "NEGATIVE_AMOUNT", "data_quality", "high", f"Negative amount reported - {where}",
                f"A negative allocation or expenditure was reported. {figures} {DISCLAIMER}",
                "Check the source table for a sign/typing error or a refund/adjustment entry, and confirm with the "
                "publishing department.", **base))
        if "expenditure_without_allocation" in flags:
            out.append(AlertCandidate(
                "ZERO_ALLOCATION_WITH_EXPENDITURE", "utilization", "medium", f"Expenditure with zero allocation - {where}",
                f"Expenditure was reported against a zero allocation, so utilization cannot be computed. {figures} "
                f"{DISCLAIMER}",
                "Verify whether funds came from unspent balances or another head, or whether the allocation is "
                "missing in the source.", **base))
        if pct is None:
            continue
        if partial and settings.alert_skip_partial_periods:
            continue
        if pct < settings.alert_low_utilization_pct:
            sev = "high" if pct < settings.alert_critical_low_utilization_pct else "medium"
            out.append(AlertCandidate(
                "LOW_UTILIZATION", "utilization", sev, f"Low fund utilization ({pct:.1f}%) - {where}",
                f"Utilization of {pct:.2f}% is below the configured threshold of "
                f"{settings.alert_low_utilization_pct:.0f}% (high severity below "
                f"{settings.alert_critical_low_utilization_pct:.0f}%). {figures} "
                f"Unspent: INR {_fmt(r.unspent_crore)} crore. {DISCLAIMER}",
                "Check whether expenditure reporting is complete for the period (FMR updates can lag), and review "
                "release timing and implementation bottlenecks with the State programme unit.",
                metric_value=pct, threshold_value=settings.alert_low_utilization_pct, **base))
        if pct > settings.alert_over_utilization_pct:
            out.append(AlertCandidate(
                "OVER_UTILIZATION", "utilization", "medium", f"Expenditure exceeds allocation ({pct:.1f}%) - {where}",
                f"Reported expenditure is {pct:.2f}% of the allocation (threshold "
                f"{settings.alert_over_utilization_pct:.0f}%). {figures} Note: some sources count State share and "
                f"opening unspent balances in expenditure, which can legitimately exceed the approval. {DISCLAIMER}",
                "Confirm the accounting basis of both figures in the source notes, then check for supplementary "
                "approvals or use of previous-year balances.",
                metric_value=pct, threshold_value=settings.alert_over_utilization_pct, **base))

    # --- one-sided records (missing counterpart) ---
    # Only within source families that report BOTH sides; an allocation-only dataset is not "missing" anything.
    both_sides = set(alloc["comparability_group"].dropna()) & set(exp["comparability_group"].dropna())
    for r in pairs.itertuples(index=False):
        if r.comparability_group not in both_sides:
            continue
        a_missing, e_missing = pd.isna(r.allocation_id), pd.isna(r.expenditure_id)
        a_na = not a_missing and (r.allocated_crore is None or pd.isna(r.allocated_crore))
        e_na = not e_missing and (r.spent_crore is None or pd.isna(r.spent_crore))
        if a_missing or e_missing or a_na or e_na:
            missing = ("allocation" if (a_missing or a_na) else "expenditure")
            out.append(AlertCandidate(
                "MISSING_COUNTERPART", "data_quality", "low",
                f"Missing {missing} figure - {r.region_name}, {r.scheme}, FY {r.financial_year} ({r.reporting_period})",
                f"The {missing} value is not reported (or not available in a comparable source) for this region and "
                f"period, so utilization cannot be computed. {DISCLAIMER}",
                "Check whether the source marks the value as not available, or whether the region is reported under "
                "a different name.", region_code=r.region_code, scheme=r.scheme, financial_year=r.financial_year,
                reporting_period=r.reporting_period, source_records=_pair_sources(r),
                subject=(r.comparability_group, missing)))

    # --- conflicting records within a comparability group ---
    if len(result.conflicts):
        for key, grp in result.conflicts.groupby(["side", "comparability_group", "region_code", "scheme",
                                                   "financial_year", "reporting_period"], dropna=False):
            side, group, region, scheme, fy, period = key
            values = ", ".join(_fmt(v) for v in grp["amount_crore"])
            out.append(AlertCandidate(
                "CONFLICTING_RECORDS", "data_quality", "medium",
                f"Conflicting {side} records - {grp['region_name'].iloc[0]}, {scheme}, FY {fy} ({period})",
                f"{len(grp)} {side} records from comparable sources cover the same region, scheme and period "
                f"(values in crore: {values}). They were excluded from utilization. {DISCLAIMER}",
                "Identify which source/version is authoritative and disable or correct the other dataset.",
                region_code=region, scheme=scheme, financial_year=fy, reporting_period=period,
                source_records=[_src("budget_allocations" if side == "allocation" else "expenditures", row.id,
                                     row.dataset_id, row.source_record_ref, row.dataset_name)
                                for row in grp.itertuples(index=False)],
                subject=(group, side)))

    out.extend(_yoy_rules(alloc, "allocation", "budget_allocations", settings))
    out.extend(_yoy_rules(exp, "expenditure", "expenditures", settings))
    out.extend(_missing_period_rules(alloc, exp))
    return out


def _yoy_rules(df: pd.DataFrame, label: str, table: str, settings: Settings) -> list[AlertCandidate]:
    """Change vs the previous financial year (full-year periods, same source family/category/region/scheme)."""
    out: list[AlertCandidate] = []
    if df.empty:
        return out
    full = df[(df["reporting_period"] == "FY") & df["amount_crore"].notna()]
    for key, grp in full.groupby(["comparability_group", "region_code", "scheme", "category"], dropna=False):
        grp = grp.sort_values("financial_year")
        prev = None
        for r in grp.itertuples(index=False):
            if prev is not None and int(r.financial_year[:4]) == int(prev.financial_year[:4]) + 1:
                p, c = Decimal(str(prev.amount_crore)), Decimal(str(r.amount_crore))
                if p > 0:
                    change = float((c - p) / p * 100)
                    if abs(change) >= settings.alert_yoy_change_pct:
                        out.append(AlertCandidate(
                            "YOY_CHANGE", "trend", "medium" if abs(change) >= 2 * settings.alert_yoy_change_pct else "low",
                            f"{label.capitalize()} changed {change:+.1f}% vs previous year - {r.region_name}, {r.scheme}, "
                            f"FY {r.financial_year}",
                            f"{r.category}: INR {_fmt(p)} crore in FY {prev.financial_year} vs INR {_fmt(c)} crore in "
                            f"FY {r.financial_year} ({change:+.2f}%; threshold +/-{settings.alert_yoy_change_pct:.0f}%). "
                            f"{DISCLAIMER}",
                            "Check for scheme restructuring, a change in what the figure covers, or a unit/typing "
                            "error in either year.",
                            region_code=r.region_code, scheme=r.scheme, financial_year=r.financial_year,
                            reporting_period=r.reporting_period, metric_value=change,
                            threshold_value=settings.alert_yoy_change_pct,
                            source_records=[_src(table, prev.id, prev.dataset_id, prev.source_record_ref, prev.dataset_name),
                                            _src(table, r.id, r.dataset_id, r.source_record_ref, r.dataset_name)],
                            subject=(key[0], label, r.category)))
            prev = r
    return out


def _missing_period_rules(alloc: pd.DataFrame, exp: pd.DataFrame) -> list[AlertCandidate]:
    """Within a source family, flag regions absent from a (year, period) that most other regions report."""
    out: list[AlertCandidate] = []
    df = pd.concat([alloc, exp], ignore_index=True)
    df = df[df["comparability_group"].notna()]
    if df.empty:
        return out
    for group, g in df.groupby("comparability_group"):
        all_regions = set(g["region_code"])
        names = dict(zip(g["region_code"], g["region_name"]))
        if len(all_regions) < 4:
            continue
        for (fy, period), gp in g.groupby(["financial_year", "reporting_period"]):
            present = set(gp["region_code"])
            if len(present) < 0.5 * len(all_regions):
                continue
            for code in sorted(all_regions - present):
                out.append(AlertCandidate(
                    "MISSING_PERIOD", "data_quality", "low",
                    f"No data for FY {fy} ({period}) - {names.get(code, code)}",
                    f"{names.get(code, code)} appears in other periods of this source but has no records for FY {fy} "
                    f"({period}), while {len(present)} of {len(all_regions)} regions do. {DISCLAIMER}",
                    "Check whether the region is missing from the source table or reported under a different name.",
                    region_code=code, financial_year=fy, reporting_period=period, subject=(group,)))
    return out


def run_detection(db: Session, settings: Settings | None = None) -> dict[str, int]:
    """Evaluate all rules and upsert alerts by fingerprint. Reviewer status is preserved."""
    settings = settings or get_settings()
    f = FundFilters(include_partial=True, include_national=False)
    candidates = evaluate(allocation_frame(db, f), expenditure_frame(db, f), settings)
    regions = {code: rid for code, rid in db.execute(select(Region.code, Region.id))}
    now = utcnow()
    stats = defaultdict(int)
    seen: set[str] = set()
    existing = {a.fingerprint: a for a in db.scalars(select(Alert).where(Alert.alert_type.in_(
        ["utilization", "data_quality", "trend"])).where(Alert.rule_code != "INGESTION_REJECTIONS"))}

    for c in candidates:
        fp = c.fingerprint
        if fp in seen:
            continue
        seen.add(fp)
        alert = existing.get(fp)
        fields = dict(rule_code=c.rule_code, alert_type=c.alert_type, severity=c.severity, title=c.title[:300],
                      explanation=c.explanation, recommended_action=c.recommended_action,
                      region_id=regions.get(c.region_code), scheme=c.scheme, financial_year=c.financial_year,
                      reporting_period=c.reporting_period, metric_value=c.metric_value,
                      threshold_value=c.threshold_value, source_records=c.source_records)
        if alert is None:
            db.add(Alert(fingerprint=fp, status="open", first_detected_at=now, last_detected_at=now, **fields))
            stats["created"] += 1
        else:
            for k, v in fields.items():
                setattr(alert, k, v)
            alert.last_detected_at = now
            if alert.status == "resolved" and (alert.resolution_note or "").startswith("[auto]"):
                alert.status, alert.resolution_note, alert.reviewed_at = "open", None, None
                stats["reopened"] += 1
            stats["updated"] += 1

    for fp, alert in existing.items():
        if fp not in seen and alert.status in ACTIVE_STATUSES:
            alert.status, alert.resolution_note, alert.reviewed_at = "resolved", AUTO_NOTE, now
            stats["auto_resolved"] += 1
    db.flush()
    logger.info("Anomaly detection: %s", dict(stats))
    return dict(stats)
