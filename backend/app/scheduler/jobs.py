"""Background refresh scheduling.

A single APScheduler interval job ("tick") runs every SCHEDULER_TICK_SECONDS and syncs each enabled dataset
whose `next_sync_at` is due. Overlap protection is the database lock in ingestion_service, so running
several backend instances (each with a scheduler) is safe: only one acquires a given dataset's lock.
Set SCHEDULER_ENABLED=false on all but one instance (or run scripts/sync_datasets.py from cron) if preferred.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import or_, select

from app.core.config import get_settings
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import Dataset
from app.services import ingestion_service

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None
_warned_no_key = False


def due_dataset_ids() -> list[int]:
    with SessionLocal() as db:
        q = (select(Dataset.id).where(Dataset.is_enabled.is_(True), Dataset.resource_id.is_not(None),
                                      Dataset.is_sample.is_(False))
             .where(or_(Dataset.next_sync_at.is_(None), Dataset.next_sync_at <= utcnow()))
             .order_by(Dataset.next_sync_at))
        return list(db.scalars(q))


def tick() -> None:
    global _warned_no_key
    settings = get_settings()
    with SessionLocal() as db:
        ingestion_service.recover_interrupted_jobs(db, settings)
    if not settings.api_key_configured:
        if not _warned_no_key:
            logger.warning("Scheduled sync skipped: DATA_GOV_IN_API_KEY is not configured")
            _warned_no_key = True
        return
    for dataset_id in due_dataset_ids():
        try:
            job = ingestion_service.run_sync(dataset_id, "scheduled", SessionLocal, settings=settings)
            with SessionLocal() as db:
                ingestion_service.audit_sync(db, job)
        except ingestion_service.SyncInProgress:
            logger.info("Dataset %s is already being synced elsewhere; skipping", dataset_id)
        except Exception:
            logger.exception("Scheduled sync of dataset %s crashed", dataset_id)


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler
    settings = get_settings()
    if not settings.scheduler_enabled or _scheduler is not None:
        return _scheduler
    _scheduler = BackgroundScheduler(timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1})
    # First tick shortly after startup (note: next_run_time=None would add the job *paused*)
    _scheduler.add_job(tick, "interval", seconds=settings.scheduler_tick_seconds, id="dataset-refresh-tick",
                       next_run_time=datetime.now(timezone.utc) + timedelta(seconds=30))
    _scheduler.start()
    logger.info("Scheduler started (tick every %ss)", settings.scheduler_tick_seconds)
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def scheduler_status() -> dict:
    settings = get_settings()
    job = _scheduler.get_job("dataset-refresh-tick") if _scheduler else None
    return {
        "enabled": settings.scheduler_enabled,
        "running": bool(_scheduler and _scheduler.running),
        "tick_seconds": settings.scheduler_tick_seconds,
        "next_tick_at": job.next_run_time.replace(tzinfo=None) if job and job.next_run_time else None,
        "api_key_configured": settings.api_key_configured,
        "default_refresh_interval_minutes": settings.data_refresh_interval,
    }
