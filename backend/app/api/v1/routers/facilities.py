from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import read_access
from app.db.session import get_db
from app.schemas.analytics import FacilityOut, FacilityStatOut, FacilitySummaryRow
from app.schemas.common import Page
from app.services import health_analytics

router = APIRouter(prefix="/facilities", tags=["facilities"], dependencies=[Depends(read_access)])


@router.get("", response_model=Page[FacilityOut])
def list_facilities(region_code: str | None = Query(None, max_length=8), facility_type: str | None = None,
                    search: str | None = Query(None, max_length=100), limit: int = Query(50, ge=1, le=500),
                    offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    """Individual facilities (from facility-directory datasets)."""
    total, items = health_analytics.list_facilities(db, region_code, facility_type, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/statistics", response_model=list[FacilityStatOut])
def statistics(region_code: str | None = Query(None, max_length=8), facility_type: str | None = None,
               metric: str | None = Query(None, pattern="^(count|beds)$"),
               area: str | None = Query(None, pattern="^(rural|urban|total)$"), dataset_id: int | None = None,
               db: Session = Depends(get_db)):
    """Aggregate facility / bed counts per State/UT."""
    return health_analytics.facility_statistics(db, region_code, facility_type, metric, area, dataset_id)


@router.get("/summary", response_model=list[FacilitySummaryRow])
def summary(db: Session = Depends(get_db)):
    """National totals (sum of States/UTs) per dataset and facility type. Datasets are never summed together."""
    return health_analytics.facility_summary(db)
