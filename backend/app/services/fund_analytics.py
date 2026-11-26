"""Fund utilization analytics.

    Unspent amount   = Allocated budget - Actual expenditure
    Utilization (%)  = Actual expenditure / Allocated budget * 100

Allocation and expenditure are paired ONLY within the same comparability group (same source family and
accounting basis), region, scheme, financial year and reporting period. Figures are never altered: negative
balances and utilization above 100% are returned as-is and flagged for investigation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BudgetAllocation, Dataset, Expenditure, Region
from app.utils.regions import NATIONAL_CODE

PAIR_KEYS = ["comparability_group", "region_code", "scheme", "financial_year", "reporting_period"]
TWO_DP = Decimal("0.01")


@dataclass
class Utilization:
    allocated: Decimal | None
    spent: Decimal | None
    unspent: Decimal | None
    utilization_pct: Decimal | None
    flags: list[str] = field(default_factory=list)


def _dec(v: Any) -> Decimal | None:
    if v is None or (isinstance(v, float) and v != v):
        return None
    return v if isinstance(v, Decimal) else Decimal(str(v))


def compute_utilization(allocated: Any, spent: Any) -> Utilization:
    """Pure calculation used everywhere (and unit tested). Missing inputs give None, never zero."""
    a, s = _dec(allocated), _dec(spent)
    flags: list[str] = []
    if a is None:
        flags.append("missing_allocation")
    if s is None:
        flags.append("missing_expenditure")
    if (a is not None and a < 0) or (s is not None and s < 0):
        flags.append("negative_amount")
    if a is None or s is None:
        return Utilization(a, s, None, None, flags)
    unspent = (a - s).quantize(TWO_DP, ROUND_HALF_UP)
    if a == 0:
        flags.append("zero_allocation")
        if s > 0:
            flags.append("expenditure_without_allocation")
        return Utilization(a, s, unspent, None, flags)
    pct = (s / a * 100).quantize(TWO_DP, ROUND_HALF_UP)
    if pct > 100:
        flags.append("over_utilization")
    if unspent < 0:
        flags.append("negative_balance")
    return Utilization(a, s, unspent, pct, flags)


@dataclass
class FundFilters:
    financial_year: str | None = None
    region_code: str | None = None
    scheme: str | None = None
    comparability_group: str | None = None
    include_partial: bool = True
    include_national: bool = False


def _frame(db: Session, model, category_attr: str, f: FundFilters) -> pd.DataFrame:
    q = (select(model.id, model.dataset_id, Dataset.name.label("dataset_name"), Dataset.resource_id,
                Dataset.source_url, Region.code.label("region_code"), Region.name.label("region_name"),
                model.scheme, getattr(model, category_attr).label("category"), model.financial_year,
                model.reporting_period, model.is_partial_period, model.comparability_group, model.amount_crore,
                model.source_record_ref)
         .join(Region, Region.id == model.region_id).join(Dataset, Dataset.id == model.dataset_id))
    if f.financial_year:
        q = q.where(model.financial_year == f.financial_year)
    if f.region_code:
        q = q.where(Region.code == f.region_code)
    if f.scheme:
        q = q.where(model.scheme == f.scheme)
    if f.comparability_group:
        q = q.where(model.comparability_group == f.comparability_group)
    if not f.include_partial:
        q = q.where(model.is_partial_period.is_(False))
    if not f.include_national:
        q = q.where(Region.code != NATIONAL_CODE)
    rows = db.execute(q).mappings().all()
    cols = ["id", "dataset_id", "dataset_name", "resource_id", "source_url", "region_code", "region_name", "scheme",
            "category", "financial_year", "reporting_period", "is_partial_period", "comparability_group",
            "amount_crore", "source_record_ref"]
    return pd.DataFrame([dict(r) for r in rows], columns=cols)


def allocation_frame(db: Session, f: FundFilters) -> pd.DataFrame:
    return _frame(db, BudgetAllocation, "budget_category", f)


def expenditure_frame(db: Session, f: FundFilters) -> pd.DataFrame:
    return _frame(db, Expenditure, "expenditure_category", f)


@dataclass
class PairResult:
    pairs: pd.DataFrame  # one row per comparable (allocation, expenditure) key, incl. one-sided rows
    conflicts: pd.DataFrame  # keys with more than one record on a side (not paired)


def pair_allocations(alloc: pd.DataFrame, exp: pd.DataFrame) -> PairResult:
    """Outer-join allocations and expenditures on the comparability key. Rows without a comparability group
    are never paired (their basis is unknown)."""
    alloc = alloc[alloc["comparability_group"].notna()]
    exp = exp[exp["comparability_group"].notna()]
    conflicts = []
    clean = []
    for side, df in (("allocation", alloc), ("expenditure", exp)):
        counts = df.groupby(PAIR_KEYS, dropna=False)["id"].transform("count") if len(df) else pd.Series(dtype=int)
        dup = df[counts > 1] if len(df) else df
        if len(dup):
            conflicts.append(dup.assign(side=side))
        clean.append(df[counts <= 1] if len(df) else df)
    a, e = clean
    a = a.rename(columns={"id": "allocation_id", "amount_crore": "allocated_crore", "category": "allocation_category",
                          "source_record_ref": "allocation_source_ref", "dataset_id": "allocation_dataset_id",
                          "dataset_name": "allocation_dataset", "resource_id": "allocation_resource_id",
                          "source_url": "allocation_source_url", "is_partial_period": "allocation_partial"})
    e = e.rename(columns={"id": "expenditure_id", "amount_crore": "spent_crore", "category": "expenditure_category",
                          "source_record_ref": "expenditure_source_ref", "dataset_id": "expenditure_dataset_id",
                          "dataset_name": "expenditure_dataset", "resource_id": "expenditure_resource_id",
                          "source_url": "expenditure_source_url", "is_partial_period": "expenditure_partial",
                          "region_name": "region_name_e"})
    merged = a.merge(e, on=PAIR_KEYS, how="outer")
    if len(merged):
        merged["region_name"] = merged["region_name"].fillna(merged["region_name_e"])
        merged["is_partial_period"] = merged["allocation_partial"].eq(True) | merged["expenditure_partial"].eq(True)
        calc = [compute_utilization(r.allocated_crore, r.spent_crore)
                for r in merged[["allocated_crore", "spent_crore"]].itertuples(index=False)]
        merged["unspent_crore"] = [c.unspent for c in calc]
        merged["utilization_pct"] = [c.utilization_pct for c in calc]
        merged["flags"] = [c.flags for c in calc]
        merged = merged.drop(columns=["region_name_e", "allocation_partial", "expenditure_partial"])
        merged = merged.sort_values(["financial_year", "region_name", "scheme"]).reset_index(drop=True)
    conflict_df = pd.concat(conflicts) if conflicts else pd.DataFrame(columns=[*alloc.columns, "side"])
    return PairResult(merged, conflict_df)


def _f(v: Any) -> float | None:
    d = _dec(v)
    return None if d is None else float(d)


def clean_value(v: Any) -> Any:
    """Convert pandas/numpy/Decimal scalars into JSON-friendly Python values (NaN -> None)."""
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, Decimal):
        return float(v)
    return v


def _records(df: pd.DataFrame) -> list[dict]:
    return [{k: clean_value(v) for k, v in r.items()} for r in df.to_dict(orient="records")]


def _aggregate(pairs: pd.DataFrame, by: list[str]) -> list[dict]:
    """Totals over complete pairs only (both sides present) so the utilization is like-for-like."""
    if pairs.empty:
        return []
    complete = pairs[pairs["allocated_crore"].notna() & pairs["spent_crore"].notna()]
    rows = []
    for key, grp in complete.groupby(by, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        alloc = sum((_dec(v) for v in grp["allocated_crore"]), Decimal(0))
        spent = sum((_dec(v) for v in grp["spent_crore"]), Decimal(0))
        u = compute_utilization(alloc, spent)
        rows.append({**dict(zip(by, key)), "allocated_crore": float(alloc), "spent_crore": float(spent),
                     "unspent_crore": _f(u.unspent), "utilization_pct": _f(u.utilization_pct),
                     "regions": int(grp["region_code"].nunique()), "pairs": int(len(grp)),
                     "is_partial_period": bool(grp["is_partial_period"].any())})
    return rows


def fund_pairs(db: Session, f: FundFilters) -> PairResult:
    return pair_allocations(allocation_frame(db, f), expenditure_frame(db, f))


def fund_summary(db: Session, f: FundFilters) -> dict:
    alloc, exp = allocation_frame(db, f), expenditure_frame(db, f)
    result = pair_allocations(alloc, exp)
    pairs = result.pairs
    complete = pairs[pairs["allocated_crore"].notna() & pairs["spent_crore"].notna()] if len(pairs) else pairs
    matched_alloc = sum((_dec(v) for v in complete.get("allocated_crore", [])), Decimal(0))
    matched_spent = sum((_dec(v) for v in complete.get("spent_crore", [])), Decimal(0))
    u = compute_utilization(matched_alloc, matched_spent) if len(complete) else None

    notes = ["Totals and utilization use only allocation-expenditure pairs from the same source family, "
             "region, scheme, financial year and reporting period."]
    if len(complete) and complete["is_partial_period"].any():
        notes.append("Includes partial-year periods (e.g. 'up to Q2'); utilization for those periods is not "
                     "comparable with full-year figures.")
    unpaired = len(pairs) - len(complete) if len(pairs) else 0
    if unpaired:
        notes.append(f"{unpaired} allocation or expenditure records have no comparable counterpart and are "
                     "excluded from utilization.")
    if len(result.conflicts):
        notes.append(f"{len(result.conflicts)} conflicting records were excluded (see Alerts).")

    return {
        "matched_allocation_crore": float(matched_alloc) if len(complete) else None,
        "matched_expenditure_crore": float(matched_spent) if len(complete) else None,
        "unspent_crore": _f(u.unspent) if u else None,
        "utilization_pct": _f(u.utilization_pct) if u else None,
        "reported_allocation_records": int(len(alloc)),
        "reported_expenditure_records": int(len(exp)),
        "reported_allocation_crore_by_category": _sum_by_category(alloc),
        "reported_expenditure_crore_by_category": _sum_by_category(exp),
        "comparable_pairs": int(len(complete)),
        "unpaired_records": int(unpaired),
        "conflicting_records": int(len(result.conflicts)),
        "regions_covered": int(complete["region_code"].nunique()) if len(complete) else 0,
        "financial_years": sorted(set(alloc["financial_year"]).union(exp["financial_year"])),
        "schemes": sorted(set(alloc["scheme"]).union(exp["scheme"])),
        "comparability_groups": sorted({g for g in set(alloc["comparability_group"]).union(exp["comparability_group"]) if g}),
        "by_year": _aggregate(pairs, ["comparability_group", "scheme", "financial_year", "reporting_period"]),
        "notes": notes,
    }


def _sum_by_category(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []
    out = []
    for (cat, scheme, fy, period), g in df.groupby(["category", "scheme", "financial_year", "reporting_period"]):
        vals = [_dec(v) for v in g["amount_crore"] if _dec(v) is not None]
        out.append({"category": cat, "scheme": scheme, "financial_year": fy, "reporting_period": period,
                    "amount_crore": float(sum(vals, Decimal(0))) if vals else None,
                    "records": int(len(g)), "missing_values": int(len(g) - len(vals))})
    return out


def fund_regions(db: Session, f: FundFilters) -> list[dict]:
    return _records(fund_pairs(db, f).pairs)


def fund_by_scheme(db: Session, f: FundFilters) -> list[dict]:
    return _aggregate(fund_pairs(db, f).pairs, ["comparability_group", "scheme", "financial_year", "reporting_period"])
