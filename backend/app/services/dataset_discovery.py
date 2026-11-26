"""Dataset discovery & registration.

Discovery uses the documented resource API: requesting one record of a resource returns its metadata
(title, organisation, field list, last update). Resource IDs are found on each dataset's page on
https://data.gov.in (the "API" tab shows /resource/<resource-id>).
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.etl.profiles import available_profiles
from app.models import Dataset
from app.services.data_gov_client import DataGovClient, _parse_updated
from app.services.dataset_catalog import VERIFIED_CATALOG

RESOURCE_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
CATEGORIES = ["budget", "expenditure", "budget_expenditure", "facilities", "health_indicator", "scheme", "other"]


def is_valid_resource_id(value: str) -> bool:
    return bool(RESOURCE_ID_RE.match(value or ""))


def inspect_resource(client: DataGovClient, resource_id: str) -> dict:
    """Return verified metadata for a resource (raises DataGovError if not accessible)."""
    if not is_valid_resource_id(resource_id):
        raise ValueError("Resource ID must be a UUID like 'fc770332-1bce-41c1-866e-8236b3830fe4'")
    meta = client.fetch_metadata(resource_id)
    return {
        "resource_id": resource_id,
        "title": meta.get("title"),
        "organisation": meta.get("org"),
        "org_type": meta.get("org_type"),
        "sector": meta.get("sector"),
        "fields": [{"id": f.get("id"), "name": f.get("name"), "type": f.get("type")} for f in meta.get("field") or []],
        "total_records": meta.get("total"),
        "source_updated_at": _parse_updated(meta),
        "source_url": client.resource_url(resource_id),
    }


def seed_catalog(db: Session) -> int:
    """Insert verified catalog entries that are not registered yet. Never overwrites admin changes."""
    existing = set(db.scalars(select(Dataset.slug)))
    added = 0
    for entry in VERIFIED_CATALOG:
        if entry["slug"] in existing:
            continue
        if entry["profile"] not in available_profiles():
            raise ValueError(f"Catalog entry {entry['slug']} uses unknown profile {entry['profile']}")
        db.add(Dataset(**{"api_status": "unverified", "is_enabled": True, **entry}))
        added += 1
    db.commit()
    return added
