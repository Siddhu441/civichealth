"""Synchronization orchestration: lock -> job record -> extract -> transform -> validate -> load -> analytics.

Guarantees
- One sync per dataset at a time, across processes/instances (database-backed `sync_locks`).
- Every attempt is recorded in `ingestion_jobs`, including failures.
- Loading is a single transaction: a failed refresh leaves the last successful version untouched.
- Upserts are keyed on (dataset_id, record_key) so repeated syncs never duplicate records.
- Success is reported only after the response was validated and the transaction committed.
"""
from __future__ import annotations

import logging
import os
import socket
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import redact
from app.db.base import utcnow
from app.etl.extract import ExtractError, ExtractResult, extract_from_api, extract_from_file
from app.etl.load import load_records
from app.etl.transform import transform
from app.etl.validators import ValidationFailure, validate_extracted_rows, validate_output
from app.models import Alert, Dataset, IngestionJob, Region, RejectedRecord, SyncLock
from app.services import anomaly_detection, audit_service
from app.services.data_gov_client import DataGovClient, DataGovError
from app.utils.parsing import hash_payload, stable_hash

logger = logging.getLogger(__name__)

OWNER_ID = f"{socket.gethostname()}:{os.getpid()}"
MAX_REJECTED_STORED = 1000


class SyncInProgress(Exception):
    pass


class SyncError(Exception):
    pass


# ------------------------------------------------------------------ locking
def acquire_lock(session_factory: sessionmaker, dataset_id: int, ttl_minutes: int, owner: str = OWNER_ID) -> bool:
    now = utcnow()
    with session_factory() as db:
        try:
            db.add(SyncLock(dataset_id=dataset_id, owner=owner, acquired_at=now,
                            expires_at=now + timedelta(minutes=ttl_minutes)))
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
        # Take over only an expired lock (atomic conditional update)
        res = db.execute(update(SyncLock)
                         .where(SyncLock.dataset_id == dataset_id, SyncLock.expires_at < now)
                         .values(owner=owner, acquired_at=now, expires_at=now + timedelta(minutes=ttl_minutes)))
        db.commit()
        return res.rowcount == 1


def release_lock(session_factory: sessionmaker, dataset_id: int, owner: str = OWNER_ID) -> None:
    with session_factory() as db:
        db.execute(delete(SyncLock).where(SyncLock.dataset_id == dataset_id, SyncLock.owner == owner))
        db.commit()


# ------------------------------------------------------------------ helpers
def _next_after_success(ds: Dataset, settings: Settings):
    return utcnow() + timedelta(minutes=ds.refresh_interval_minutes or settings.data_refresh_interval)


def _next_after_failure(ds: Dataset, settings: Settings):
    """Bounded exponential backoff: 5, 10, 20 ... minutes, capped and never beyond the normal interval."""
    interval = ds.refresh_interval_minutes or settings.data_refresh_interval
    minutes = min(5 * 2 ** max(ds.consecutive_failures - 1, 0), settings.sync_failure_backoff_max_minutes, interval)
    return utcnow() + timedelta(minutes=minutes)


def _processing_fingerprint(content_hash: str, profile: str, options: dict, group: str | None) -> str:
    """Change detection covers the source content AND how we process it (profile/options/group)."""
    return hash_payload({"content": content_hash, "profile": profile, "options": options, "group": group})


def _fail(session_factory, job_id: int, dataset_id: int, message: str, settings: Settings,
          http_status: int | None = None) -> IngestionJob:
    with session_factory() as db:
        job = db.get(IngestionJob, job_id)
        ds = db.get(Dataset, dataset_id)
        job.status = "failed"
        job.error_summary = message[:4000]
        job.completed_at = utcnow()
        job.http_status = http_status or job.http_status
        ds.sync_status = "failed"
        ds.consecutive_failures += 1
        ds.last_error = message[:4000]
        ds.next_sync_at = _next_after_failure(ds, settings)
        db.commit()
        db.refresh(job)
        logger.warning("Sync of dataset %s failed: %s", ds.slug, message)
        return job


def _rejection_alert(db: Session, ds: Dataset, job: IngestionJob, reasons: list[str]) -> None:
    fp = stable_hash("INGESTION_REJECTIONS", ds.id)
    alert = db.scalar(select(Alert).where(Alert.fingerprint == fp))
    if job.records_rejected == 0:
        if alert and alert.status in anomaly_detection.ACTIVE_STATUSES:
            alert.status, alert.resolution_note, alert.reviewed_at = "resolved", anomaly_detection.AUTO_NOTE, utcnow()
        return
    sample = "; ".join(sorted(set(reasons))[:5])
    fields = dict(
        rule_code="INGESTION_REJECTIONS", alert_type="data_quality",
        severity="medium" if job.records_rejected > max(5, job.records_fetched * 0.1) else "low",
        title=f"{job.records_rejected} source records rejected - {ds.name[:200]}",
        explanation=(f"Sync job #{job.id} rejected {job.records_rejected} of {job.records_fetched} source rows "
                     f"during validation. Examples: {sample}. {anomaly_detection.DISCLAIMER}"),
        recommended_action="Review the rejected rows under Data Sources -> job details. Fix region aliases or the "
                           "transform profile if the rows are valid, or report the issue to the publisher.",
        metric_value=float(job.records_rejected), source_records=[{"table": "ingestion_jobs", "id": job.id,
                                                                    "dataset_id": ds.id, "dataset": ds.name}],
    )
    now = utcnow()
    if alert is None:
        db.add(Alert(fingerprint=fp, status="open", first_detected_at=now, last_detected_at=now, **fields))
    else:
        for k, v in fields.items():
            setattr(alert, k, v)
        alert.last_detected_at = now
        if alert.status == "resolved":
            alert.status, alert.resolution_note = "open", None


# ------------------------------------------------------------------ main entry point
def run_sync(
    dataset_id: int,
    trigger: str,
    session_factory: sessionmaker,
    user_id: int | None = None,
    file: tuple[bytes, str] | None = None,
    force: bool = False,
    client_factory: Callable[[], DataGovClient] | None = None,
    settings: Settings | None = None,
) -> IngestionJob:
    settings = settings or get_settings()
    client_factory = client_factory or (lambda: DataGovClient(settings=settings))

    with session_factory() as db:
        ds = db.get(Dataset, dataset_id)
        if ds is None:
            raise SyncError(f"Dataset {dataset_id} not found")
        if file is None and not ds.resource_id:
            raise SyncError("Dataset has no data.gov.in resource ID; use file import instead")

    if not acquire_lock(session_factory, dataset_id, settings.sync_lock_ttl_minutes):
        raise SyncInProgress(f"A synchronization for dataset {dataset_id} is already running")

    try:
        # 1. Record the attempt before doing anything else
        with session_factory() as db:
            ds = db.get(Dataset, dataset_id)
            job = IngestionJob(
                dataset_id=ds.id, trigger=trigger, triggered_by_user_id=user_id,
                source_type="file" if file else "api", status="running", started_at=utcnow(), heartbeat_at=utcnow(),
                source_url=None if file else DataGovClient(api_key="", settings=settings).resource_url(ds.resource_id),
                source_filename=file[1][:255] if file else None, reporting_period=ds.reporting_period,
            )
            db.add(job)
            ds.last_sync_attempt_at = utcnow()
            ds.sync_status = "running"
            db.commit()
            job_id = job.id
            resource_id, last_hash = ds.resource_id, ds.last_content_hash
            profile, options, group = ds.profile, dict(ds.profile_options or {}), ds.comparability_group
            previous_fetched = db.scalar(
                select(IngestionJob.records_fetched)
                .where(IngestionJob.dataset_id == ds.id, IngestionJob.status.in_(["success", "partial"]))
                .order_by(IngestionJob.id.desc()).limit(1))

        # 2. Extract (no DB transaction held open during network I/O)
        try:
            if file:
                extracted: ExtractResult = extract_from_file(*file)
            else:
                with client_factory() as client:
                    extracted = extract_from_api(client, resource_id)
            validate_extracted_rows(len(extracted.frame), extracted.total_reported)
        except (DataGovError, ExtractError, ValidationFailure) as exc:
            return _fail(session_factory, job_id, dataset_id, redact(str(exc), [settings.data_gov_in_api_key]),
                         settings, getattr(exc, "status_code", None))
        except Exception as exc:  # unexpected - still recorded, never reported as success
            logger.exception("Unexpected extraction error")
            return _fail(session_factory, job_id, dataset_id,
                         f"Unexpected error: {redact(str(exc), [settings.data_gov_in_api_key])}", settings)

        processing_hash = _processing_fingerprint(extracted.content_hash, profile, options, group)
        meta = {k: v for k, v in extracted.metadata.items() if k != "fields"}

        # 3. Unchanged source -> record and stop (manual 'force' re-processes)
        if not force and last_hash and processing_hash == last_hash:
            with session_factory() as db:
                job, ds = db.get(IngestionJob, job_id), db.get(Dataset, dataset_id)
                job.status = "unchanged"
                job.records_fetched = len(extracted.frame)
                job.records_skipped = len(extracted.frame)
                job.http_status, job.pages_fetched = extracted.http_status, extracted.pages_fetched
                job.content_hash, job.source_updated_at = extracted.content_hash, extracted.source_updated_at
                job.response_metadata = meta
                job.completed_at = utcnow()
                ds.sync_status, ds.consecutive_failures, ds.last_error = "success", 0, None
                ds.last_successful_sync_at = utcnow()
                ds.next_sync_at = _next_after_success(ds, settings)
                if extracted.source_type == "api":
                    ds.api_status, ds.api_verified_at = "yes", utcnow()
                db.commit()
                db.refresh(job)
                return job

        # 4. Transform + validate
        try:
            output = transform(extracted.frame, profile, options)
            validate_output(output, previous_fetched, len(extracted.frame))
        except (ValidationFailure, ValueError, KeyError) as exc:
            return _fail(session_factory, job_id, dataset_id, f"Validation failed: {exc}", settings,
                         extracted.http_status)

        # 5. Load atomically
        try:
            with session_factory() as db:
                job, ds = db.get(IngestionJob, job_id), db.get(Dataset, dataset_id)
                job.heartbeat_at = utcnow()
                stats = load_records(db, ds, job_id, output.records)
                for rej in output.rejected[:MAX_REJECTED_STORED]:
                    db.add(RejectedRecord(ingestion_job_id=job_id, dataset_id=ds.id, row_number=rej.row_number,
                                          reason=rej.reason[:500], raw_data=rej.raw))
                job.records_fetched = len(extracted.frame)
                job.records_inserted, job.records_updated = stats.inserted, stats.updated
                job.records_unchanged, job.records_skipped = stats.unchanged, output.skipped
                job.records_rejected = len(output.rejected)
                job.http_status, job.pages_fetched = extracted.http_status, extracted.pages_fetched
                job.content_hash, job.source_updated_at = extracted.content_hash, extracted.source_updated_at
                job.response_metadata = meta
                job.warnings = output.warnings
                job.status = "partial" if output.rejected else "success"
                job.completed_at = utcnow()

                ds.sync_status, ds.consecutive_failures, ds.last_error = job.status, 0, None
                ds.last_successful_sync_at = utcnow()
                ds.last_content_hash = processing_hash
                ds.source_updated_at = extracted.source_updated_at or ds.source_updated_at
                ds.next_sync_at = _next_after_success(ds, settings)
                if extracted.source_type == "api":
                    ds.api_status, ds.api_verified_at = "yes", utcnow()
                    api_fields = [f.get("name") or f.get("id") for f in extracted.metadata.get("fields", [])]
                    if api_fields:
                        ds.available_fields = api_fields

                _rejection_alert(db, ds, job, [r.reason for r in output.rejected])
                anomaly_detection.run_detection(db, settings)
                db.commit()
                db.refresh(job)
        except Exception as exc:
            logger.exception("Load failed; transaction rolled back")
            return _fail(session_factory, job_id, dataset_id,
                         f"Load failed (no changes saved): {redact(str(exc), [settings.data_gov_in_api_key])}",
                         settings, extracted.http_status)

        logger.info("Synced %s: +%s ~%s =%s rejected=%s", dataset_id, stats.inserted, stats.updated,
                    stats.unchanged, len(output.rejected))
        return job
    finally:
        release_lock(session_factory, dataset_id)


def recover_interrupted_jobs(db: Session, settings: Settings | None = None) -> int:
    """Mark jobs left 'running' by a crashed process as interrupted. Re-running them is safe (idempotent load)."""
    settings = settings or get_settings()
    cutoff = utcnow() - timedelta(minutes=settings.sync_lock_ttl_minutes)
    stale = db.scalars(select(IngestionJob).where(IngestionJob.status == "running",
                                                  IngestionJob.started_at < cutoff)).all()
    for job in stale:
        if job.heartbeat_at and job.heartbeat_at >= cutoff:
            continue
        job.status = "interrupted"
        job.completed_at = utcnow()
        job.error_summary = "Process stopped before the job finished; no partial data was committed. Re-run sync."
        ds = db.get(Dataset, job.dataset_id)
        if ds and ds.sync_status == "running":
            ds.sync_status = "interrupted"
            ds.next_sync_at = utcnow()
    db.execute(delete(SyncLock).where(SyncLock.expires_at < utcnow()))
    db.commit()
    return len(stale)


def ensure_regions(db: Session) -> None:
    from app.utils.regions import REGIONS

    existing = set(db.scalars(select(Region.code)))
    for r in REGIONS:
        if r.code not in existing:
            db.add(Region(code=r.code, name=r.name, region_type=r.region_type))
    db.commit()


def audit_sync(db: Session, job: IngestionJob, actor=None) -> None:
    audit_service.record(db, "dataset.sync", outcome="success" if job.status in ("success", "partial", "unchanged")
                         else "failure", actor=actor, resource_type="dataset", resource_id=job.dataset_id,
                         details={"job_id": job.id, "status": job.status, "trigger": job.trigger})
