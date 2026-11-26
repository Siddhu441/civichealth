from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import read_access
from app.db.session import get_db
from app.schemas.analytics import DashboardSummary
from app.services.dashboard_service import dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(read_access)])


@router.get("/summary", response_model=DashboardSummary)
def summary(financial_year: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), db: Session = Depends(get_db)):
    return dashboard_summary(db, financial_year)
