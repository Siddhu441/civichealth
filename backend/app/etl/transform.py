"""Transformation: normalize a raw frame and convert rows into canonical records via a dataset profile."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.utils.parsing import normalize_column, stable_hash, hash_payload
from app.utils.regions import RegionDef, is_group_row, resolve_region

# Canonical targets and the fields that identify one record (configurable natural keys).
DEFAULT_KEYS: dict[str, tuple[str, ...]] = {
    "budget": ("scheme", "budget_category", "financial_year", "reporting_period"),
    "expenditure": ("scheme", "expenditure_category", "financial_year", "reporting_period"),
    "facility_stat": ("facility_type", "metric", "area", "reporting_period"),
    "indicator": ("indicator_code", "population_group", "reporting_period"),
    "facility": ("facility_code",),
}


@dataclass
class CanonicalRecord:
    target: str
    region: RegionDef
    values: dict[str, Any]
    key_fields: tuple[str, ...]
    source_ref: str
    raw: dict[str, Any]
    row_number: int

    @property
    def record_key(self) -> str:
        return stable_hash(self.target, self.region.code, *[self.values.get(k) for k in self.key_fields])

    @property
    def content_hash(self) -> str:
        return hash_payload({"region": self.region.code, **self.values})


@dataclass
class Rejection:
    row_number: int | None
    reason: str
    raw: dict[str, Any]


@dataclass
class TransformOutput:
    records: list[CanonicalRecord] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)
    skipped: int = 0
    warnings: list[str] = field(default_factory=list)

    def warn(self, msg: str) -> None:
        if msg not in self.warnings and len(self.warnings) < 200:
            self.warnings.append(msg)


def prepare_frame(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Normalize column names (keeping a map back to the original labels) and trim string values."""
    labels: dict[str, str] = {}
    cols: list[str] = []
    for c in frame.columns:
        n = normalize_column(c) or "column"
        base, i = n, 2
        while n in labels:
            n = f"{base}_{i}"
            i += 1
        labels[n] = str(c)
        cols.append(n)
    out = frame.copy()
    out.columns = cols
    for c in cols:
        out[c] = out[c].map(lambda v: v.strip() if isinstance(v, str) else v)
    # Drop fully empty rows
    out = out.loc[~out.apply(lambda r: all(v in (None, "") for v in r), axis=1)]
    return out.reset_index(drop=True), labels


def find_region_column(columns: list[str], preferred: str | list[str] | None = None) -> str | None:
    prefs = [preferred] if isinstance(preferred, str) else list(preferred or [])
    for p in prefs:
        if normalize_column(p) in columns:
            return normalize_column(p)
    for c in columns:
        if c.startswith("state") or c in ("name_of_the_state_ut", "name_of_state_ut", "region"):
            return c
    for c in columns:
        if "state" in c:
            return c
    return None


def resolve_row_region(raw_value: Any, out: TransformOutput, row_number: int, raw: dict) -> RegionDef | None:
    """Resolve a region; group/subtotal rows are skipped, unknown names are rejected (never guessed)."""
    if raw_value in (None, ""):
        out.rejected.append(Rejection(row_number, "missing region name", raw))
        return None
    region = resolve_region(raw_value)
    if region is None:
        if is_group_row(raw_value):
            out.skipped += 1
            out.warn(f"Skipped group/subtotal row '{raw_value}'")
        else:
            out.rejected.append(Rejection(row_number, f"unrecognized region '{raw_value}'", raw))
        return None
    return region


def transform(frame: pd.DataFrame, profile: str, options: dict[str, Any] | None = None) -> TransformOutput:
    from app.etl.profiles import get_profile  # local import avoids a cycle

    prepared, labels = prepare_frame(frame)
    output = get_profile(profile)(prepared, labels, options or {})
    return deduplicate(output)


def deduplicate(output: TransformOutput) -> TransformOutput:
    """Collapse exact duplicates. Conflicting duplicates (same natural key, different values) are ALL
    rejected: picking one would silently choose a figure the source itself does not agree on."""
    seen: dict[str, CanonicalRecord] = {}
    conflicted: set[str] = set()
    for rec in output.records:
        key = rec.record_key
        prev = seen.get(key)
        if prev is None:
            seen[key] = rec
        elif prev.content_hash == rec.content_hash:
            output.skipped += 1
            output.warn(f"Exact duplicate of row {prev.row_number} skipped (row {rec.row_number})")
        else:
            conflicted.add(key)
            output.rejected.append(Rejection(
                rec.row_number,
                f"conflicting duplicate: same key as row {prev.row_number} ({rec.region.name}, "
                + ", ".join(f"{k}={rec.values.get(k)}" for k in rec.key_fields) + ") but different values",
                rec.raw,
            ))
    for key in conflicted:
        first = seen[key]
        output.rejected.append(Rejection(first.row_number, "conflicting duplicate (first occurrence)", first.raw))
    output.records = [r for k, r in seen.items() if k not in conflicted]
    return output
