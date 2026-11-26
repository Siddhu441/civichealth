"""Extraction: turn an API response or an uploaded CSV/Excel file into a raw string DataFrame."""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd

from app.services.data_gov_client import DataGovClient, FetchResult
from app.utils.parsing import hash_payload


class ExtractError(Exception):
    pass


@dataclass
class ExtractResult:
    frame: pd.DataFrame  # original column labels, all values as strings (no type coercion yet)
    source_type: str  # api | file
    source_url: str | None = None
    source_filename: str | None = None
    http_status: int | None = None
    pages_fetched: int = 0
    total_reported: int | None = None
    content_hash: str = ""
    source_updated_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def _records_to_frame(records: list[dict], fields: list[dict]) -> pd.DataFrame:
    """API records are keyed by field *id*; rename to the human field *name* so CSV and API inputs align."""
    id_to_name = {f.get("id"): (f.get("name") or f.get("id")) for f in fields if f.get("id")}
    frame = pd.DataFrame.from_records(records) if records else pd.DataFrame()
    frame = frame.rename(columns=lambda c: id_to_name.get(c, c))
    return frame.astype(object).where(pd.notna(frame), None)


def extract_from_api(client: DataGovClient, resource_id: str, filters: dict[str, str] | None = None) -> ExtractResult:
    result: FetchResult = client.fetch_all(resource_id, filters=filters)
    frame = _records_to_frame(result.records, result.fields)
    return ExtractResult(
        frame=frame,
        source_type="api",
        source_url=result.source_url,
        http_status=result.http_status,
        pages_fetched=result.pages_fetched,
        total_reported=result.total,
        content_hash=hash_payload(result.records),
        source_updated_at=result.source_updated_at,
        metadata={**result.metadata, "fields": result.fields},
    )


def extract_from_file(content: bytes, filename: str) -> ExtractResult:
    name = filename.lower()
    try:
        if name.endswith(".csv"):
            text = None
            for enc in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    text = content.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            frame = pd.read_csv(io.StringIO(text or ""), dtype=str, keep_default_na=False)
        elif name.endswith((".xlsx", ".xls")):
            frame = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
        else:
            raise ExtractError("Unsupported file type. Upload a .csv or .xlsx file downloaded from data.gov.in")
    except ExtractError:
        raise
    except Exception as exc:  # pandas raises many error types for malformed input
        raise ExtractError(f"Could not read file '{filename}': {exc}") from exc

    frame.columns = [str(c).strip() for c in frame.columns]
    frame = frame.loc[:, [c for c in frame.columns if not c.lower().startswith("unnamed")]]
    records = frame.to_dict(orient="records")
    return ExtractResult(
        frame=frame,
        source_type="file",
        source_filename=filename,
        total_reported=len(frame),
        content_hash=hash_payload(records),
        metadata={"columns": list(frame.columns)},
    )
