"""Parsing helpers for column names, financial years, periods and numeric values in Indian government data."""
from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal, InvalidOperation

MISSING_TOKENS = {"", "-", "--", "na", "n.a.", "n.a", "nil", "none", "null", "nan", "not available", "*", "#", "..."}

# Multipliers to convert an amount into INR crore
UNIT_TO_CRORE = {
    "crore": Decimal("1"),
    "lakh": Decimal("0.01"),
    "thousand": Decimal("0.0001"),
    "rupee": Decimal("0.0000001"),
}


def normalize_column(name: object) -> str:
    """'2022-23 - App' -> '2022_23_app'; API ids like '_2022_23___app' map to the same value."""
    s = str(name).strip().lower()
    s = s.replace("&", " and ").replace("%", " pct ")
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return re.sub(r"_+", "_", s).strip("_")


def parse_financial_year(value: object) -> str | None:
    """Return 'YYYY-YY' for inputs such as '2022-23', '2022_23', 'FY 2022-2023', '2022-23 (up to Q2)'."""
    if value is None:
        return None
    s = str(value)
    m = re.search(r"(19|20)(\d{2})\s*[-_/–]\s*((?:19|20)?\d{2})", s)
    if not m:
        return None
    start = int(m.group(1) + m.group(2))
    end_raw = m.group(3)
    end = int(end_raw[-2:])
    if (start + 1) % 100 != end:
        return None
    return f"{start}-{end:02d}"


def parse_period(label: object) -> tuple[str, bool]:
    """Extract a reporting period from a column label. Returns (period, is_partial)."""
    s = str(label or "").lower()
    m = re.search(r"up\s*_?\s*to\s*_?\s*q\s*_?([1-4])", s)
    if m:
        return f"up to Q{m.group(1)}", m.group(1) != "4"
    m = re.search(r"\bq\s*_?([1-4])\b", s)
    if m:
        return f"Q{m.group(1)}", True
    if "provisional" in s:
        return "FY (provisional)", False
    return "FY", False


def parse_number(value: object) -> tuple[Decimal | None, str | None]:
    """Parse an Indian-formatted number. Returns (value, warning). Never invents a value for missing data."""
    if value is None:
        return None, None
    if isinstance(value, bool):
        return None, "boolean is not a number"
    if isinstance(value, (int, float, Decimal)):
        if isinstance(value, float) and value != value:  # NaN
            return None, None
        return Decimal(str(value)), None
    s = str(value).strip()
    if s.lower() in MISSING_TOKENS:
        return None, None
    warning = None
    if re.search(r"[*#@$^]+$", s):
        warning = f"footnote marker removed from '{s}'"
        s = re.sub(r"[*#@$^]+$", "", s).strip()
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "").strip()
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None, f"not a number: '{value}'"
    return (-d if negative else d), warning


def to_crore(amount: Decimal | None, unit: str) -> Decimal | None:
    if amount is None:
        return None
    try:
        factor = UNIT_TO_CRORE[unit]
    except KeyError as exc:
        raise ValueError(f"Unknown amount unit '{unit}'. Expected one of {sorted(UNIT_TO_CRORE)}") from exc
    return (amount * factor).quantize(Decimal("0.0001"))


def stable_hash(*parts: object) -> str:
    payload = json.dumps([str(p) if p is not None else None for p in parts], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def hash_payload(obj: object) -> str:
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
