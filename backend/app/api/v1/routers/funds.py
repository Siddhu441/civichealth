from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import read_access
from app.db.session import get_db
from app.schemas.analytics import FundRegionRow, FundSummary, FundYearRow
from app.services.fund_analytics import FundFilters, fund_by_scheme, fund_regions, fund_summary

router = APIRouter(prefix="/funds", tags=["funds"], dependencies=[Depends(read_access)])

FY = Query(None, pattern=r"^\d{4}-\d{2}$", description="Financial year, e.g. 2023-24")


def _filters(financial_year: str | None = FY, region_code: str | None = Query(None, max_length=8),
             scheme: str | None = Query(None, max_length=200), comparability_group: str | None = None,
             include_partial: bool = Query(True, description="Include partial-year periods such as 'up to Q2'")
             ) -> FundFilters:
    return FundFilters(financial_year=financial_year, region_code=region_code, scheme=scheme,
                       comparability_group=comparability_group, include_partial=include_partial)


@router.get("/summary", response_model=FundSummary)
def summary(f: FundFilters = Depends(_filters), db: Session = Depends(get_db)):
    return fund_summary(db, f)


@router.get("/regions", response_model=list[FundRegionRow])
def regions(f: FundFilters = Depends(_filters), db: Session = Depends(get_db)):
    """Per-region allocation vs expenditure with unspent amount, utilization and data flags."""
    return fund_regions(db, f)


@router.get("/schemes", response_model=list[FundYearRow])
def schemes(f: FundFilters = Depends(_filters), db: Session = Depends(get_db)):
    return fund_by_scheme(db, f)
