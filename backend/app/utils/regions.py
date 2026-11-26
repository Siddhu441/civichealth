"""Canonical States/UTs of India and normalization of the many spellings used by source datasets."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RegionDef:
    code: str
    name: str
    region_type: str  # state | union_territory | national


REGIONS: list[RegionDef] = [
    RegionDef("IN", "All India", "national"),
    # States
    RegionDef("AP", "Andhra Pradesh", "state"),
    RegionDef("AR", "Arunachal Pradesh", "state"),
    RegionDef("AS", "Assam", "state"),
    RegionDef("BR", "Bihar", "state"),
    RegionDef("CG", "Chhattisgarh", "state"),
    RegionDef("GA", "Goa", "state"),
    RegionDef("GJ", "Gujarat", "state"),
    RegionDef("HR", "Haryana", "state"),
    RegionDef("HP", "Himachal Pradesh", "state"),
    RegionDef("JH", "Jharkhand", "state"),
    RegionDef("KA", "Karnataka", "state"),
    RegionDef("KL", "Kerala", "state"),
    RegionDef("MP", "Madhya Pradesh", "state"),
    RegionDef("MH", "Maharashtra", "state"),
    RegionDef("MN", "Manipur", "state"),
    RegionDef("ML", "Meghalaya", "state"),
    RegionDef("MZ", "Mizoram", "state"),
    RegionDef("NL", "Nagaland", "state"),
    RegionDef("OD", "Odisha", "state"),
    RegionDef("PB", "Punjab", "state"),
    RegionDef("RJ", "Rajasthan", "state"),
    RegionDef("SK", "Sikkim", "state"),
    RegionDef("TN", "Tamil Nadu", "state"),
    RegionDef("TS", "Telangana", "state"),
    RegionDef("TR", "Tripura", "state"),
    RegionDef("UP", "Uttar Pradesh", "state"),
    RegionDef("UK", "Uttarakhand", "state"),
    RegionDef("WB", "West Bengal", "state"),
    # Union Territories
    RegionDef("AN", "Andaman and Nicobar Islands", "union_territory"),
    RegionDef("CH", "Chandigarh", "union_territory"),
    RegionDef("DH", "Dadra and Nagar Haveli and Daman and Diu", "union_territory"),
    RegionDef("DL", "Delhi", "union_territory"),
    RegionDef("JK", "Jammu and Kashmir", "union_territory"),
    RegionDef("LA", "Ladakh", "union_territory"),
    RegionDef("LD", "Lakshadweep", "union_territory"),
    RegionDef("PY", "Puducherry", "union_territory"),
    # Pre-2020 UTs that still appear separately in older datasets (merged into DH in Jan 2020).
    # Kept distinct so historical rows are not silently merged.
    RegionDef("DN", "Dadra and Nagar Haveli (pre-2020)", "union_territory"),
    RegionDef("DD", "Daman and Diu (pre-2020)", "union_territory"),
]

NATIONAL_CODE = "IN"


def normalize_key(name: str) -> str:
    s = str(name).lower().strip()
    s = s.replace("&", " and ")
    s = re.sub(r"\(.*?\)", " ", s) if not re.search(r"\(nct\)|\(ut\)", s) else s
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(the|state of|ut of|nct of)\b", " ", s)
    s = re.sub(r"\b(nct|ut)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_ALIASES: dict[str, str] = {
    # national / totals
    "all india": "IN", "india": "IN", "total": "IN", "grand total": "IN", "all india total": "IN",
    "total all india": "IN", "india total": "IN",
    # common spelling variants
    "orissa": "OD", "pondicherry": "PY", "uttaranchal": "UK", "telengana": "TS",
    "chattisgarh": "CG", "chhatisgarh": "CG", "chhattisgrah": "CG", "tamilnadu": "TN",
    "delhi": "DL", "new delhi": "DL", "nct delhi": "DL",
    "j and k": "JK", "jammu kashmir": "JK", "jammu and kashmir": "JK",
    "a and n islands": "AN", "a and n island": "AN", "andaman and nicobar": "AN",
    "andaman and nicobar island": "AN", "andaman nicobar islands": "AN", "a and n": "AN",
    "dadra and nagar haveli and daman and diu": "DH", "dnh and dd": "DH", "d and nh and d and d": "DH",
    "dadra nagar haveli and daman diu": "DH", "dnhandd": "DH", "dnh dd": "DH",
    "dadra and nagar haveli": "DN", "d and n haveli": "DN", "daman and diu": "DD", "daman diu": "DD",
    "west bangal": "WB", "arunachal": "AR", "himachal": "HP",
    # misspellings seen in live data.gov.in resources (2026-10-25)
    "pudducherry": "PY", "andaman and nicobar isalnds": "AN",
}

# Rows that are group headers/subtotals in parliamentary annexures. They are skipped, not rejected.
_GROUP_ROW_PATTERNS = [
    r"\bhigh focus\b", r"\bnon high focus\b", r"\bnorth east", r"\bne states?\b", r"\bnortheastern\b",
    r"\bsmall states\b", r"^uts?$", r"\bunion territor", r"\bsub ?total\b", r"^states?$", r"\bother\b",
]

_BY_CODE = {r.code: r for r in REGIONS}
_LOOKUP: dict[str, str] = {normalize_key(r.name): r.code for r in REGIONS}
_LOOKUP.update({normalize_key(k): v for k, v in _ALIASES.items()})


def resolve_region(name: object) -> RegionDef | None:
    """Return the canonical region for a source name, or None if not confidently recognised."""
    if name is None:
        return None
    raw = str(name).strip()
    if not raw:
        return None
    key = normalize_key(raw)
    # strip footnote markers like "Bihar*" / "Bihar #" / trailing digits "Bihar1"
    key = re.sub(r"[ 0-9]+$", "", key).strip() if key not in _LOOKUP else key
    code = _LOOKUP.get(key)
    return _BY_CODE.get(code) if code else None


def is_group_row(name: object) -> bool:
    key = normalize_key(str(name or ""))
    return any(re.search(p, key) for p in _GROUP_ROW_PATTERNS)
