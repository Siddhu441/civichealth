"""Loading: idempotent upserts keyed on (dataset_id, record_key). Runs inside the caller's transaction."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.etl.transform import CanonicalRecord
from app.models import BudgetAllocation, Dataset, Expenditure, FacilityStatistic, HealthFacility, HealthIndicator, Region

TARGET_MODELS = {
    "budget": BudgetAllocation,
    "expenditure": Expenditure,
    "facility_stat": FacilityStatistic,
    "indicator": HealthIndicator,
    "facility": HealthFacility,
}
_GROUPED = {"budget", "expenditure"}
_CHUNK = 500


@dataclass
class LoadStats:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0


def region_ids(db: Session) -> dict[str, int]:
    return {code: rid for code, rid in db.execute(select(Region.code, Region.id))}


def load_records(db: Session, dataset: Dataset, job_id: int, records: list[CanonicalRecord]) -> LoadStats:
    stats = LoadStats()
    regions = region_ids(db)
    by_target: dict[str, list[CanonicalRecord]] = {}
    for r in records:
        by_target.setdefault(r.target, []).append(r)

    for target, recs in by_target.items():
        model = TARGET_MODELS[target]
        keyed = {r.record_key: r for r in recs}
        keys = list(keyed)
        existing: dict[str, object] = {}
        for i in range(0, len(keys), _CHUNK):
            rows = db.scalars(select(model).where(model.dataset_id == dataset.id,
                                                  model.record_key.in_(keys[i:i + _CHUNK])))
            existing.update({row.record_key: row for row in rows})

        now = utcnow()
        for key, rec in keyed.items():
            fields = dict(rec.values)
            if target in _GROUPED:
                fields["comparability_group"] = dataset.comparability_group
            row = existing.get(key)
            if row is None:
                db.add(model(
                    dataset_id=dataset.id, region_id=regions[rec.region.code], record_key=key,
                    content_hash=rec.content_hash, source_record_ref=rec.source_ref[:500], raw_record=rec.raw,
                    first_ingestion_job_id=job_id, last_ingestion_job_id=job_id, **fields,
                ))
                stats.inserted += 1
            elif row.content_hash != rec.content_hash:
                for k, v in fields.items():
                    setattr(row, k, v)
                row.region_id = regions[rec.region.code]
                row.content_hash = rec.content_hash
                row.source_record_ref = rec.source_ref[:500]
                row.raw_record = rec.raw
                row.last_ingestion_job_id = job_id
                row.updated_at = now
                stats.updated += 1
            else:
                row.last_ingestion_job_id = job_id
                stats.unchanged += 1
        db.flush()
    return stats
