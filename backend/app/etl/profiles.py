"""Transform profiles: dataset-specific mappings from source layout to canonical records.

Each profile receives a frame with normalized column names (see utils.parsing.normalize_column), a map
from normalized -> original labels, and the dataset's `profile_options`. Profiles never invent values:
missing cells stay None, unparseable cells are rejected, unknown regions are rejected.
"""
from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pandas as pd

from app.etl.transform import (
    DEFAULT_KEYS,
    CanonicalRecord,
    Rejection,
    TransformOutput,
    find_region_column,
    resolve_row_region,
)
from app.utils.parsing import normalize_column, parse_financial_year, parse_number, parse_period, to_crore

ProfileFn = Callable[[pd.DataFrame, dict[str, str], dict[str, Any]], TransformOutput]

SERIAL_COLUMNS = {"sl_no", "s_no", "sr_no", "sno", "serial_no", "sl", "s_no_"}
MAX_AMOUNT_CRORE = Decimal("10000000")  # 1 crore crore: anything larger is certainly a parsing/unit error

_PROFILES: dict[str, ProfileFn] = {}


def register(name: str):
    def deco(fn: ProfileFn) -> ProfileFn:
        _PROFILES[name] = fn
        return fn
    return deco


def get_profile(name: str) -> ProfileFn:
    try:
        return _PROFILES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown transform profile '{name}'. Available: {sorted(_PROFILES)}") from exc


def available_profiles() -> list[str]:
    return sorted(_PROFILES)


# ---------------------------------------------------------------- helpers
def _raw(row: pd.Series, labels: dict[str, str]) -> dict[str, Any]:
    return {labels.get(c, c): (None if v is None else str(v)) for c, v in row.items()}


def _ref(row_number: int, region_raw: Any, column_label: str | None = None) -> str:
    ref = f"row {row_number} / region='{region_raw}'"
    return f"{ref} / column='{column_label}'" if column_label else ref


def _match_column(columns: list[str], spec: dict[str, Any]) -> str | None:
    """spec: {"column": exact} or {"match": [substrings...], "endswith": "_st"}."""
    if spec.get("column"):
        col = normalize_column(spec["column"])
        return col if col in columns else None
    parts = [normalize_column(p) for p in spec.get("match", [])]
    end = spec.get("endswith")
    for c in columns:
        if all(p in c for p in parts) and (not end or c.endswith(end)):
            return c
    return None


def _keys(target: str, options: dict[str, Any]) -> tuple[str, ...]:
    custom = (options.get("natural_keys") or {}).get(target)
    return tuple(custom) if custom else DEFAULT_KEYS[target]


def _region_column(frame: pd.DataFrame, options: dict[str, Any], out: TransformOutput) -> str | None:
    col = find_region_column(list(frame.columns), options.get("region_column"))
    if col is None:
        out.rejected.append(Rejection(None, f"no State/UT column found in {list(frame.columns)}", {}))
    return col


def _amount(cell: Any, unit: str, out: TransformOutput, row_number: int, label: str, raw: dict) -> tuple[bool, Decimal | None]:
    """Returns (ok, amount_in_crore). ok=False means the cell was rejected."""
    value, warning = parse_number(cell)
    if warning and warning.startswith("not a number"):
        out.rejected.append(Rejection(row_number, f"{label}: {warning}", raw))
        return False, None
    if warning:
        out.warn(f"Row {row_number}, {label}: {warning}")
    crore = to_crore(value, unit)
    if crore is not None and abs(crore) > MAX_AMOUNT_CRORE:
        out.rejected.append(Rejection(row_number, f"{label}: implausible amount {crore} crore (unit '{unit}'?)", raw))
        return False, None
    return True, crore


# ---------------------------------------------------------------- profiles
@register("fy_allocation_expenditure_wide")
def fy_allocation_expenditure_wide(frame: pd.DataFrame, labels: dict[str, str], options: dict[str, Any]) -> TransformOutput:
    """Wide tables with one column per (financial year [, period], measure), e.g.
    'State/UT | 2022-23 - App | 2022-23 - Exp | 2024-25 (up to Q2) - App | ...'."""
    out = TransformOutput()
    unit = options.get("unit", "crore")
    scheme = options["scheme"]
    alloc_cat = options.get("allocation_category", "Approved allocation")
    exp_cat = options.get("expenditure_category", "Expenditure")
    alloc_suffix = set(options.get("allocation_suffixes", ["app", "approval", "approved", "allocation", "be", "re"]))
    exp_suffix = set(options.get("expenditure_suffixes", ["exp", "expenditure", "utilization", "utilisation", "utilised", "utilized"]))
    region_col = _region_column(frame, options, out)
    if region_col is None:
        return out

    measure_cols: list[tuple[str, str, str, str, bool]] = []  # (col, target, fy, period, partial)
    for c in frame.columns:
        if c == region_col or c in SERIAL_COLUMNS:
            continue
        fy = parse_financial_year(c)
        suffix = c.rsplit("_", 1)[-1]
        target = "budget" if suffix in alloc_suffix else "expenditure" if suffix in exp_suffix else None
        if not fy or not target:
            out.warn(f"Ignored column '{labels.get(c, c)}' (no financial year / measure recognised)")
            continue
        period, partial = parse_period(c)
        measure_cols.append((c, target, fy, period, partial))
    if not measure_cols:
        out.rejected.append(Rejection(None, "no '<FY> - App/Exp' columns recognised", {"columns": list(labels.values())}))
        return out

    for idx, row in frame.iterrows():
        n = int(idx) + 1
        raw = _raw(row, labels)
        region = resolve_row_region(row[region_col], out, n, raw)
        if region is None:
            continue
        for col, target, fy, period, partial in measure_cols:
            ok, amount = _amount(row[col], unit, out, n, labels[col], raw)
            if not ok:
                continue
            values = {
                "scheme": scheme,
                "financial_year": fy,
                "reporting_period": period,
                "is_partial_period": partial,
                "amount_crore": amount,
                "original_value": None if row[col] is None else str(row[col])[:64],
                "original_unit": unit,
            }
            values["budget_category" if target == "budget" else "expenditure_category"] = (
                alloc_cat if target == "budget" else exp_cat
            )
            out.records.append(CanonicalRecord(target, region, values, _keys(target, options),
                                               _ref(n, row[region_col], labels[col]), raw, n))
    return out


@register("single_value_amount")
def single_value_amount(frame: pd.DataFrame, labels: dict[str, str], options: dict[str, Any]) -> TransformOutput:
    """One amount column per region for a fixed financial year (e.g. 'Central Allocation (Rs. in crore)')."""
    out = TransformOutput()
    target = options.get("target", "budget")
    region_col = _region_column(frame, options, out)
    value_col = _match_column(list(frame.columns), options.get("value_column", {}))
    if region_col is None:
        return out
    if value_col is None:
        out.rejected.append(Rejection(None, f"value column {options.get('value_column')} not found", {"columns": list(labels.values())}))
        return out
    fy = parse_financial_year(options["financial_year"])
    period, partial = options.get("reporting_period", "FY"), bool(options.get("is_partial_period", False))
    unit = options.get("unit", "crore")
    for idx, row in frame.iterrows():
        n = int(idx) + 1
        raw = _raw(row, labels)
        region = resolve_row_region(row[region_col], out, n, raw)
        if region is None:
            continue
        ok, amount = _amount(row[value_col], unit, out, n, labels[value_col], raw)
        if not ok:
            continue
        cat_field = "budget_category" if target == "budget" else "expenditure_category"
        values = {
            "scheme": options["scheme"], cat_field: options.get("category", "Allocation"),
            "financial_year": fy, "reporting_period": period, "is_partial_period": partial,
            "amount_crore": amount, "original_value": None if row[value_col] is None else str(row[value_col])[:64],
            "original_unit": unit,
        }
        out.records.append(CanonicalRecord(target, region, values, _keys(target, options),
                                           _ref(n, row[region_col]), raw, n))
    return out


@register("facility_counts")
def facility_counts(frame: pd.DataFrame, labels: dict[str, str], options: dict[str, Any]) -> TransformOutput:
    """Aggregate counts per region, one column per facility type/metric (RHS, NHP tables)."""
    out = TransformOutput()
    region_col = _region_column(frame, options, out)
    if region_col is None:
        return out
    columns = list(frame.columns)
    specs = []
    for spec in options.get("columns", []):
        col = _match_column(columns, spec)
        if col is None:
            out.warn(f"Expected column for '{spec.get('facility_type')}' ({spec.get('metric', 'count')}, "
                     f"{spec.get('area', 'total')}) not found")
            continue
        specs.append((col, spec))
    if not specs:
        out.rejected.append(Rejection(None, "none of the configured facility columns were found", {"columns": list(labels.values())}))
        return out
    period_col = _match_column(columns, {"column": options["period_column"]}) if options.get("period_column") else None

    for idx, row in frame.iterrows():
        n = int(idx) + 1
        raw = _raw(row, labels)
        region = resolve_row_region(row[region_col], out, n, raw)
        if region is None:
            continue
        period = (str(row[period_col]).strip() if period_col and row[period_col] else None) or options.get("reporting_period")
        if not period:
            out.rejected.append(Rejection(n, "missing reporting period", raw))
            continue
        for col, spec in specs:
            value, warning = parse_number(row[col])
            if warning and warning.startswith("not a number"):
                out.rejected.append(Rejection(n, f"{labels[col]}: {warning}", raw))
                continue
            if warning:
                out.warn(f"Row {n}, {labels[col]}: {warning}")
            if value is not None and value < 0:
                out.rejected.append(Rejection(n, f"{labels[col]}: negative count {value}", raw))
                continue
            values = {"facility_type": spec["facility_type"], "metric": spec.get("metric", "count"),
                      "area": spec.get("area", "total"), "reporting_period": period, "value": value}
            out.records.append(CanonicalRecord("facility_stat", region, values, _keys("facility_stat", options),
                                               _ref(n, row[region_col], labels[col]), raw, n))
    return out


@register("indicator_columns")
def indicator_columns(frame: pd.DataFrame, labels: dict[str, str], options: dict[str, Any]) -> TransformOutput:
    """Health indicators per region, one column per (indicator, population group)."""
    out = TransformOutput()
    region_col = _region_column(frame, options, out)
    if region_col is None:
        return out
    columns = list(frame.columns)
    specs = []
    for spec in options.get("indicators", []):
        col = _match_column(columns, spec)
        if col is None:
            out.warn(f"Indicator column for {spec['code']} ({spec.get('population_group', 'All')}) not found")
        else:
            specs.append((col, spec))
    if not specs:
        out.rejected.append(Rejection(None, "none of the configured indicator columns were found", {"columns": list(labels.values())}))
        return out

    for idx, row in frame.iterrows():
        n = int(idx) + 1
        raw = _raw(row, labels)
        region = resolve_row_region(row[region_col], out, n, raw)
        if region is None:
            continue
        for col, spec in specs:
            value, warning = parse_number(row[col])
            if warning and warning.startswith("not a number"):
                out.rejected.append(Rejection(n, f"{labels[col]}: {warning}", raw))
                continue
            if warning:
                out.warn(f"Row {n}, {labels[col]}: {warning}")
            if value is not None and value < 0:
                out.rejected.append(Rejection(n, f"{labels[col]}: negative indicator value {value}", raw))
                continue
            if value is not None and spec.get("unit") == "%" and value > 100:
                out.warn(f"{region.name}: {spec['code']} = {value}% exceeds 100% (kept as reported; "
                         "HMIS coverage can exceed 100% when the estimated denominator is too low)")
            values = {"indicator_code": spec["code"], "indicator_name": spec["name"],
                      "population_group": spec.get("population_group", "All"),
                      "reporting_period": spec["reporting_period"], "value": value, "unit": spec["unit"]}
            out.records.append(CanonicalRecord("indicator", region, values, _keys("indicator", options),
                                               _ref(n, row[region_col], labels[col]), raw, n))
    return out


_FACILITY_FIELDS = {
    "facility_code": ["facility_code", "facility_id", "nin_id", "nin", "hospital_id", "id"],
    "name": ["health_facility_name", "facility_name", "hospital_name", "name_of_facility", "name_of_hospital", "name", "hospital"],
    "facility_type": ["facility_type", "hospital_category", "category", "type", "hospital_type"],
    "ownership": ["ownership", "hospital_care_type", "ownership_type", "owner", "managing_authority"],
    "state": ["state", "state_name", "state_ut"],
    "district": ["district", "district_name"],
    "address": ["address", "location", "address_original_first_line"],
    "pincode": ["pincode", "pin_code", "pin"],
    "latitude": ["latitude", "lat"],
    "longitude": ["longitude", "long", "lng", "lon"],
}


@register("facility_directory")
def facility_directory(frame: pd.DataFrame, labels: dict[str, str], options: dict[str, Any]) -> TransformOutput:
    """Individual facilities (hospital directories). Column names are matched against known candidates."""
    out = TransformOutput()
    columns = list(frame.columns)
    mapping = {k: next((normalize_column(c) for c in (options.get("columns", {}).get(k, []) + cands)
                        if normalize_column(c) in columns), None)
               for k, cands in _FACILITY_FIELDS.items()}
    if not mapping["name"] or not mapping["state"]:
        out.rejected.append(Rejection(None, f"facility name/state columns not found in {list(labels.values())}", {}))
        return out
    service_cols = [normalize_column(c) for c in options.get("service_columns", []) if normalize_column(c) in columns]
    key_fields = ("facility_code",) if mapping["facility_code"] else ("name", "district", "pincode")

    def cell(row, k):
        c = mapping.get(k)
        v = row[c] if c else None
        return None if v in (None, "") else str(v).strip()

    for idx, row in frame.iterrows():
        n = int(idx) + 1
        raw = _raw(row, labels)
        region = resolve_row_region(cell(row, "state"), out, n, raw)
        if region is None:
            continue
        name = cell(row, "name")
        if not name:
            out.rejected.append(Rejection(n, "missing facility name", raw))
            continue
        coords = {}
        for k, lo, hi in (("latitude", 6, 38), ("longitude", 68, 98)):  # India bounding box
            v, _ = parse_number(cell(row, k))
            if v is not None and not (lo <= v <= hi):
                out.warn(f"Row {n}: {k} {v} outside India's bounding box; stored as missing")
                v = None
            coords[k] = v
        services = []
        for c in service_cols:
            v = str(row[c] or "")
            services.extend(s.strip() for s in v.replace(";", ",").split(",") if s.strip())
        values = {"facility_code": cell(row, "facility_code"), "name": name[:500],
                  "facility_type": cell(row, "facility_type"), "ownership": cell(row, "ownership"),
                  "district": cell(row, "district"), "address": (cell(row, "address") or "")[:1000] or None,
                  "pincode": (cell(row, "pincode") or "")[:10] or None, **coords,
                  "services": sorted(set(services)), "infrastructure": {}}
        out.records.append(CanonicalRecord("facility", region, values, key_fields, _ref(n, cell(row, "state")), raw, n))
    return out
