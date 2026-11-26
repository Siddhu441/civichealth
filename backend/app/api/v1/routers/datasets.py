from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.permissions import read_access, require_admin
from app.db.base import utcnow
from app.db.session import get_db, get_session_factory
from app.models import Dataset, IngestionJob, RejectedRecord, SyncLock, User
from app.schemas.common import Page
from app.schemas.dataset import DatasetOut, IngestionJobOut, RejectedRecordOut, SyncAccepted, SyncRequest
from app.services import audit_service, ingestion_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["datasets"])


def _get_dataset(db: Session, dataset_id: int) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    return ds


def _job_out(job: IngestionJob, include_errors: bool) -> IngestionJobOut:
    out = IngestionJobOut.model_validate(job)
    out.dataset_name = job.dataset.name if job.dataset else None
    if not include_errors and out.error_summary:
        out.error_summary = "Synchronization failed (details visible to administrators)"
    return out


@router.get("/datasets", response_model=list[DatasetOut], dependencies=[Depends(read_access)])
def list_datasets(category: str | None = None, db: Session = Depends(get_db)):
    q = select(Dataset).order_by(Dataset.category, Dataset.name)
    if category:
        q = q.where(Dataset.category == category)
    return db.scalars(q).all()


@router.get("/datasets/{dataset_id}", response_model=DatasetOut, dependencies=[Depends(read_access)])
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    return _get_dataset(db, dataset_id)


def _run_background_sync(dataset_id: int, user_id: int, force: bool, factory: sessionmaker) -> None:
    try:
        job = ingestion_service.run_sync(dataset_id, "manual", factory, user_id=user_id, force=force)
        with factory() as db:
            ingestion_service.audit_sync(db, job, actor=db.get(User, user_id))
    except ingestion_service.SyncInProgress:
        logger.info("Manual sync of %s skipped: already running", dataset_id)
    except Exception:
        logger.exception("Manual sync of dataset %s crashed", dataset_id)


@router.post("/datasets/{dataset_id}/sync", response_model=SyncAccepted, status_code=status.HTTP_202_ACCEPTED)
def trigger_sync(dataset_id: int, background: BackgroundTasks, body: SyncRequest | None = None,
                 db: Session = Depends(get_db), user: User = Depends(require_admin),
                 factory: sessionmaker = Depends(get_session_factory)):
    ds = _get_dataset(db, dataset_id)
    if not ds.resource_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This dataset has no API resource ID; use file import")
    if not get_settings().api_key_configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "DATA_GOV_IN_API_KEY is not configured on the server. See docs/api-integration.md")
    lock = db.get(SyncLock, dataset_id)
    if lock and lock.expires_at > utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "A synchronization for this dataset is already running")
    background.add_task(_run_background_sync, dataset_id, user.id, bool(body and body.force), factory)
    return SyncAccepted(detail="Synchronization started; follow progress in the job history", dataset_id=dataset_id)


@router.post("/datasets/{dataset_id}/import", response_model=IngestionJobOut)
def import_file(dataset_id: int, request: Request, file: UploadFile = File(...), force: bool = Query(False),
                db: Session = Depends(get_db), user: User = Depends(require_admin),
                factory: sessionmaker = Depends(get_session_factory)):
    """Import a CSV/XLSX downloaded from data.gov.in through the same validation/ingestion pipeline.
    (Plain `def`: FastAPI runs it in a worker thread, so the blocking sync does not stall the event loop.)"""
    _get_dataset(db, dataset_id)
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds {get_settings().max_upload_mb} MB")
    if not (file.filename or "").lower().endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Upload a .csv or .xlsx file")
    try:
        job = ingestion_service.run_sync(dataset_id, "upload", factory, user_id=user.id,
                                         file=(content, file.filename or "upload.csv"), force=force)
    except ingestion_service.SyncInProgress as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    audit_service.record(db, "dataset.import", outcome="success" if job.status != "failed" else "failure",
                         actor=user, resource_type="dataset", resource_id=dataset_id,
                         details={"job_id": job.id, "status": job.status, "filename": file.filename},
                         ip_address=request.client.host if request.client else None)
    with factory() as s:
        return _job_out(s.get(IngestionJob, job.id), include_errors=True)


@router.get("/ingestion-jobs", response_model=Page[IngestionJobOut])
def list_jobs(dataset_id: int | None = None, status_filter: str | None = Query(None, alias="status"),
              limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
              db: Session = Depends(get_db), user: User | None = Depends(read_access)):
    q = select(IngestionJob)
    if dataset_id:
        q = q.where(IngestionJob.dataset_id == dataset_id)
    if status_filter:
        q = q.where(IngestionJob.status == status_filter)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    jobs = db.scalars(q.order_by(IngestionJob.id.desc()).limit(limit).offset(offset)).unique().all()
    is_admin = bool(user and user.role == "admin")
    return Page(items=[_job_out(j, is_admin) for j in jobs], total=total, limit=limit, offset=offset)


@router.get("/ingestion-jobs/{job_id}/rejected", response_model=Page[RejectedRecordOut],
            dependencies=[Depends(require_admin)])
def rejected_records(job_id: int, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0),
                     db: Session = Depends(get_db)):
    q = select(RejectedRecord).where(RejectedRecord.ingestion_job_id == job_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(RejectedRecord.id).limit(limit).offset(offset)).all()
    return Page(items=rows, total=total, limit=limit, offset=offset)
