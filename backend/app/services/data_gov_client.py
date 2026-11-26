"""Client for the official data.gov.in (Open Government Data Platform India) resource API.

Contract used (documented on https://data.gov.in -> each resource -> "API"):
    GET {base}/resource/{resource_id}?api-key=KEY&format=json&offset=N&limit=M[&filters[field]=value]

The JSON response contains resource metadata (title, org, field[], updated, ...) together with
`total`, `count`, `limit`, `offset` and `records`. Nothing beyond these documented parameters is sent.
"""
from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import redact

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class DataGovError(Exception):
    """Base error. Messages are always redacted (never contain the API key)."""

    def __init__(self, message: str, status_code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class DataGovConfigError(DataGovError):
    pass


class DataGovAuthError(DataGovError):
    pass


class DataGovResponseError(DataGovError):
    pass


@dataclass
class FetchResult:
    resource_id: str
    records: list[dict[str, Any]]
    fields: list[dict[str, Any]]
    total: int
    pages_fetched: int
    http_status: int
    source_url: str  # redacted, safe to persist / display
    metadata: dict[str, Any] = field(default_factory=dict)
    source_updated_at: datetime | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


def _parse_updated(meta: dict[str, Any]) -> datetime | None:
    """Parse 'updated' (unix seconds) or 'updated_date' (ISO) into naive UTC."""
    raw = meta.get("updated")
    try:
        if raw not in (None, ""):
            return datetime.fromtimestamp(int(raw), tz=timezone.utc).replace(tzinfo=None)
    except (TypeError, ValueError, OSError):
        pass
    iso = meta.get("updated_date")
    if iso:
        try:
            return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
        except ValueError:
            return None
    return None


class DataGovClient:
    def __init__(
        self,
        api_key: str | None = None,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
    ):
        self.settings = settings or get_settings()
        self.api_key = (api_key if api_key is not None else self.settings.data_gov_in_api_key) or ""
        self.base_url = self.settings.data_gov_in_base_url.rstrip("/")
        self._sleep = sleep
        self._client = httpx.Client(
            timeout=httpx.Timeout(self.settings.data_gov_in_timeout_seconds),
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "CivicHealth/1.0 (+data ingestion)"},
            follow_redirects=True,
        )

    # -- context manager -------------------------------------------------
    def __enter__(self) -> DataGovClient:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # -- helpers ---------------------------------------------------------
    def _redact(self, text: str) -> str:
        return redact(text, [self.api_key])

    def resource_url(self, resource_id: str) -> str:
        return f"{self.base_url}/resource/{resource_id}"

    def _require_key(self) -> None:
        if not self.api_key.strip():
            raise DataGovConfigError(
                "DATA_GOV_IN_API_KEY is not configured on the backend. Register at https://data.gov.in, "
                "copy the key from 'My Account', and set it in backend/.env."
            )

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), self.settings.data_gov_in_backoff_max_seconds)
            except ValueError:
                pass
        base = self.settings.data_gov_in_backoff_base_seconds * (2 ** attempt)
        return min(base + random.uniform(0, base * 0.25), self.settings.data_gov_in_backoff_max_seconds)

    # -- core request ----------------------------------------------------
    def _get_page(self, resource_id: str, offset: int, limit: int, filters: dict[str, str] | None) -> tuple[dict, int]:
        self._require_key()
        params: dict[str, Any] = {"api-key": self.api_key, "format": "json", "offset": offset, "limit": limit}
        for k, v in (filters or {}).items():
            params[f"filters[{k}]"] = v
        url = self.resource_url(resource_id)
        max_retries = self.settings.data_gov_in_max_retries
        last_error: DataGovError | None = None

        for attempt in range(max_retries + 1):
            try:
                resp = self._client.get(url, params=params)
            except httpx.TimeoutException:
                last_error = DataGovError(f"Timeout calling {url}", retryable=True)
            except httpx.TransportError as exc:
                last_error = DataGovError(f"Network error calling {url}: {self._redact(str(exc))}", retryable=True)
            else:
                if resp.status_code in (401, 403):
                    raise DataGovAuthError(
                        f"data.gov.in rejected the request ({resp.status_code}). Check DATA_GOV_IN_API_KEY "
                        f"and that resource {resource_id} is accessible to your key.",
                        status_code=resp.status_code,
                    )
                if resp.status_code == 404:
                    raise DataGovResponseError(f"Resource {resource_id} not found (404)", status_code=404)
                if resp.status_code in RETRYABLE_STATUS:
                    last_error = DataGovError(
                        f"data.gov.in returned HTTP {resp.status_code}", status_code=resp.status_code, retryable=True
                    )
                    if attempt < max_retries:
                        delay = self._backoff(attempt, resp.headers.get("Retry-After"))
                        logger.warning("Retryable HTTP %s for %s; retry %s in %.1fs", resp.status_code, resource_id,
                                       attempt + 1, delay)
                        self._sleep(delay)
                        continue
                    break
                if resp.status_code != 200:
                    raise DataGovResponseError(
                        f"Unexpected HTTP {resp.status_code} from data.gov.in", status_code=resp.status_code
                    )
                return self._validate_payload(resp, resource_id), resp.status_code

            if attempt < max_retries:
                delay = self._backoff(attempt, None)
                logger.warning("%s; retry %s in %.1fs", last_error, attempt + 1, delay)
                self._sleep(delay)

        assert last_error is not None
        raise DataGovError(f"Giving up after {max_retries + 1} attempts: {last_error}",
                           status_code=last_error.status_code, retryable=True)

    def _validate_payload(self, resp: httpx.Response, resource_id: str) -> dict:
        try:
            payload = resp.json()
        except ValueError:
            raise DataGovResponseError("data.gov.in response was not valid JSON", status_code=resp.status_code)
        if not isinstance(payload, dict):
            raise DataGovResponseError("data.gov.in response JSON is not an object")
        status = str(payload.get("status", "ok")).lower()
        if status not in ("ok", "success") or payload.get("error"):
            msg = self._redact(str(payload.get("message") or payload.get("error") or status))
            if "key" in msg.lower():
                raise DataGovAuthError(f"data.gov.in error: {msg}", status_code=resp.status_code)
            raise DataGovResponseError(f"data.gov.in error: {msg}", status_code=resp.status_code)
        records = payload.get("records")
        if not isinstance(records, list):
            raise DataGovResponseError("data.gov.in response is missing a 'records' list")
        if any(not isinstance(r, dict) for r in records):
            raise DataGovResponseError("data.gov.in 'records' contains non-object entries")
        try:
            payload["total"] = int(payload.get("total", len(records)))
        except (TypeError, ValueError):
            raise DataGovResponseError("data.gov.in 'total' is not an integer")
        return payload

    # -- public API ------------------------------------------------------
    def fetch_metadata(self, resource_id: str) -> dict[str, Any]:
        """Fetch resource metadata (title, org, fields, updated, total) using a 1-record request."""
        payload, _ = self._get_page(resource_id, offset=0, limit=1, filters=None)
        return {k: v for k, v in payload.items() if k != "records"}

    def fetch_all(self, resource_id: str, filters: dict[str, str] | None = None,
                  page_size: int | None = None) -> FetchResult:
        page_size = page_size or self.settings.data_gov_in_page_size
        records: list[dict] = []
        offset, pages, total, meta, status = 0, 0, 0, {}, 200

        while True:
            payload, status = self._get_page(resource_id, offset, page_size, filters)
            pages += 1
            if pages == 1:
                meta = {k: v for k, v in payload.items() if k != "records"}
                total = payload["total"]
            batch = payload["records"]
            records.extend(batch)
            offset += len(batch)
            if not batch or offset >= total:
                break
            if pages >= self.settings.data_gov_in_max_pages:
                raise DataGovResponseError(
                    f"Stopped after {pages} pages ({offset}/{total} records); raise DATA_GOV_IN_MAX_PAGES if expected"
                )
            self._sleep(self.settings.data_gov_in_request_delay_seconds)

        if len(records) < total:
            raise DataGovResponseError(f"Incomplete fetch: received {len(records)} of {total} records")

        return FetchResult(
            resource_id=resource_id,
            records=records,
            fields=list(meta.get("field") or []),
            total=total,
            pages_fetched=pages,
            http_status=status,
            source_url=self.resource_url(resource_id),
            metadata={k: meta.get(k) for k in ("title", "org", "org_type", "sector", "source", "updated",
                                                "updated_date", "created_date", "version", "message", "status",
                                                "desc", "catalog_uuid", "visualizable", "external_ws")
                      if k in meta},
            source_updated_at=_parse_updated(meta),
        )
