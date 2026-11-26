from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import read_access
from app.db.session import get_db
from app.schemas.analytics import IndicatorInfo, IndicatorValue, SpendingComparison
from app.services import health_analytics

router = APIRouter(prefix="/health-impact", tags=["health impact"], dependencies=[Depends(read_access)])


@router.get("/indicators", response_model=list[IndicatorInfo])
def indicators(db: Session = Depends(get_db)):
    """Available indicators with units, periods, sources and coverage (regions with/without values)."""
    return health_analytics.list_indicators(db)


@router.get("/indicators/{indicator_code}/values", response_model=list[IndicatorValue])
def indicator_values(indicator_code: str, population_group: str | None = None, reporting_period: str | None = None,
                     db: Session = Depends(get_db)):
    return health_analytics.indicator_values(db, indicator_code, population_group, reporting_period)


@router.get("/comparison", response_model=SpendingComparison)
def comparison(indicator_code: str, financial_year: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
               population_group: str = "All", reporting_period: str | None = None,
               comparability_group: str | None = None,
               measure: str = Query("utilization_pct", pattern="^(utilization_pct|spent_crore|allocated_crore)$"),
               db: Session = Depends(get_db)):
    """Descriptive regional comparison of a fund measure against a health indicator (not causal)."""
    return health_analytics.spending_vs_indicator(db, indicator_code, population_group, financial_year,
                                                  reporting_period, comparability_group, measure)
