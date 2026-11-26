from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import read_access
from app.db.session import get_db
from app.models import Region
from app.schemas.analytics import RegionOut

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    """Liveness + database connectivity. Reports whether an API key is configured (never the key)."""
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    body = {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unavailable",
            "data_gov_in_api_key_configured": get_settings().api_key_configured,
            "environment": get_settings().environment}
    return JSONResponse(body, status_code=200 if db_ok else 503)


@router.get("/regions", response_model=list[RegionOut], dependencies=[Depends(read_access)])
def regions(db: Session = Depends(get_db)):
    return db.scalars(select(Region).order_by(Region.name)).all()
