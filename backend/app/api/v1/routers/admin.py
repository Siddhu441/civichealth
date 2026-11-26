from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.core.security import hash_password
from app.db.session import get_db
from app.etl.profiles import available_profiles
from app.models import AuditLog, Dataset, User
from app.scheduler.jobs import scheduler_status
from app.schemas.auth import UserCreate, UserOut, UserUpdate
from app.schemas.common import Page
from app.schemas.dataset import DatasetAdminOut, DatasetCreate, DatasetUpdate, ResourceInspection
from app.services import audit_service
from app.services.data_gov_client import DataGovClient, DataGovError
from app.services.dataset_discovery import CATEGORIES, inspect_resource

router = APIRouter(prefix="/admin", tags=["admin"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


# ------------------------------------------------------------------ status
@router.get("/status")
def status_info(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """API connection configuration and scheduler state (never returns the key itself)."""
    failing = db.scalar(select(func.count(Dataset.id)).where(Dataset.sync_status == "failed")) or 0
    return {"scheduler": scheduler_status(), "datasets_failing": failing, "profiles": available_profiles(),
            "categories": CATEGORIES}


@router.post("/resources/{resource_id}/inspect", response_model=ResourceInspection)
def inspect(resource_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    """Call data.gov.in for a resource's metadata - verifies the ID and the API key work."""
    try:
        with DataGovClient() as client:
            result = inspect_resource(client, resource_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    except DataGovError as exc:
        audit_service.record(db, "resource.inspect", outcome="failure", actor=user, resource_type="resource",
                             resource_id=resource_id, details={"error": str(exc)}, ip_address=_ip(request))
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc))
    audit_service.record(db, "resource.inspect", actor=user, resource_type="resource", resource_id=resource_id,
                         ip_address=_ip(request))
    return result


# ------------------------------------------------------------------ datasets
@router.get("/datasets", response_model=list[DatasetAdminOut], dependencies=[Depends(require_admin)])
def admin_datasets(db: Session = Depends(get_db)):
    return db.scalars(select(Dataset).order_by(Dataset.category, Dataset.name)).all()


@router.post("/datasets", response_model=DatasetAdminOut, status_code=status.HTTP_201_CREATED)
def register_dataset(body: DatasetCreate, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(require_admin)):
    if body.profile not in available_profiles():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown profile. Use one of {available_profiles()}")
    if body.category not in CATEGORIES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unknown category. Use one of {CATEGORIES}")
    if db.scalar(select(Dataset.id).where(Dataset.slug == body.slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A dataset with this slug already exists")
    if body.resource_id and db.scalar(select(Dataset.id).where(Dataset.resource_id == body.resource_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This resource ID is already registered")
    ds = Dataset(**body.model_dump(), api_status="unverified" if body.resource_id else "no",
                 data_format="JSON via resource API" if body.resource_id else "File import")
    db.add(ds)
    db.commit()
    audit_service.record(db, "dataset.create", actor=user, resource_type="dataset", resource_id=ds.id,
                         details={"slug": ds.slug, "resource_id": ds.resource_id}, ip_address=_ip(request))
    db.refresh(ds)
    return ds


@router.patch("/datasets/{dataset_id}", response_model=DatasetAdminOut)
def update_dataset(dataset_id: int, body: DatasetUpdate, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found")
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(ds, k, v)
    if "refresh_interval_minutes" in changes:
        ds.next_sync_at = None  # re-evaluate on next scheduler tick
    db.commit()
    audit_service.record(db, "dataset.update", actor=user, resource_type="dataset", resource_id=ds.id,
                         details={"changed": sorted(changes)}, ip_address=_ip(request))
    db.refresh(ds)
    return ds


# ------------------------------------------------------------------ users
@router.get("/users", response_model=list[UserOut], dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.id)).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists")
    user = User(name=body.name, email=body.email.lower(), hashed_password=hash_password(body.password),
                role=body.role, is_active=True)
    db.add(user)
    db.commit()
    audit_service.record(db, "user.create", actor=admin, resource_type="user", resource_id=user.id,
                         details={"email": user.email, "role": user.role}, ip_address=_ip(request))
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    changes = body.model_dump(exclude_unset=True)
    if user.id == admin.id and (changes.get("role", "admin") != "admin" or changes.get("is_active") is False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot demote or deactivate your own account")
    if "password" in changes:
        user.hashed_password = hash_password(changes.pop("password"))
    for k, v in changes.items():
        setattr(user, k, v)
    db.commit()
    audit_service.record(db, "user.update", actor=admin, resource_type="user", resource_id=user.id,
                         details={"changed": sorted(body.model_dump(exclude_unset=True))}, ip_address=_ip(request))
    db.refresh(user)
    return user


# ------------------------------------------------------------------ audit
@router.get("/audit-logs", dependencies=[Depends(require_admin)])
def audit_logs(action: str | None = None, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0),
               db: Session = Depends(get_db)) -> Page[dict]:
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action == action)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(AuditLog.id.desc()).limit(limit).offset(offset)).all()
    items = [{"id": r.id, "actor": r.actor_label, "action": r.action, "resource_type": r.resource_type,
              "resource_id": r.resource_id, "outcome": r.outcome, "details": r.details, "ip_address": r.ip_address,
              "created_at": r.created_at} for r in rows]
    return Page(items=items, total=total, limit=limit, offset=offset)
