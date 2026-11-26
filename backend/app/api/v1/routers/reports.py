from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.permissions import read_access
from app.db.session import get_db
from app.services.report_service import REPORT_KINDS, ReportError, export_report

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(read_access)])


@router.get("")
def list_reports():
    return [{"kind": k, "description": v} for k, v in REPORT_KINDS.items()]


@router.get("/export")
def export(kind: str = Query(..., description=f"One of: {', '.join(REPORT_KINDS)}"),
           format: Literal["csv", "xlsx"] = "csv",
           financial_year: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
           region_code: str | None = Query(None, max_length=8), scheme: str | None = None,
           include_partial: bool = True, alert_status: str | None = Query(None, alias="status"),
           db: Session = Depends(get_db)):
    params = {"financial_year": financial_year, "region_code": region_code, "scheme": scheme,
              "include_partial": include_partial, "status": alert_status}
    try:
        content, filename, media_type = export_report(db, kind, format, params)
    except ReportError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
    return Response(content=content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
