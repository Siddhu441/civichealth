"""data.gov.in client: configuration, authentication, pagination, retries, validation and key redaction."""
from __future__ import annotations

import json

import httpx
import pytest

from app.core.config import Settings
from app.services.data_gov_client import (
    DataGovAuthError,
    DataGovClient,
    DataGovConfigError,
    DataGovError,
    DataGovResponseError,
)

KEY = "secret-key-abc"
RID = "fc770332-1bce-41c1-866e-8236b3830fe4"


def settings(**kw) -> Settings:
    base = dict(data_gov_in_api_key=KEY, data_gov_in_max_retries=2, data_gov_in_backoff_base_seconds=0.01,
                data_gov_in_request_delay_seconds=0, data_gov_in_page_size=2)
    base.update(kw)
    return Settings(**base)


def payload(records, total, offset=0, **extra):
    return {"status": "ok", "title": "Test resource", "updated": 1735638467, "total": total, "count": len(records),
            "offset": offset, "limit": 2,
            "field": [{"id": "state_ut", "name": "State/UT", "type": "keyword"}], "records": records, **extra}


def make_client(handler, **kw):
    return DataGovClient(settings=settings(**kw), transport=httpx.MockTransport(handler), sleep=lambda s: None)


def test_requires_api_key():
    client = DataGovClient(settings=settings(data_gov_in_api_key=""), transport=httpx.MockTransport(lambda r: None))
    with pytest.raises(DataGovConfigError):
        client.fetch_all(RID)


def test_sends_documented_parameters_only():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = request.url
        return httpx.Response(200, json=payload([{"state_ut": "Bihar"}], 1))

    with make_client(handler) as c:
        c.fetch_all(RID, filters={"state_ut": "Bihar"})
    params = dict(seen["url"].params)
    assert seen["url"].path == f"/resource/{RID}"
    assert set(params) == {"api-key", "format", "offset", "limit", "filters[state_ut]"}
    assert params["format"] == "json" and params["api-key"] == KEY


def test_pagination_collects_all_pages():
    rows = [{"state_ut": f"S{i}"} for i in range(5)]
    calls = []

    def handler(request):
        off, lim = int(request.url.params["offset"]), int(request.url.params["limit"])
        calls.append(off)
        return httpx.Response(200, json=payload(rows[off:off + lim], len(rows), off))

    with make_client(handler) as c:
        res = c.fetch_all(RID)
    assert [r["state_ut"] for r in res.records] == [f"S{i}" for i in range(5)]
    assert calls == [0, 2, 4] and res.pages_fetched == 3 and res.total == 5
    assert res.source_updated_at is not None and res.metadata["title"] == "Test resource"
    assert KEY not in res.source_url


def test_retries_transient_errors_then_succeeds():
    attempts = {"n": 0}

    def handler(request):
        attempts["n"] += 1
        if attempts["n"] < 3:
            return httpx.Response(503)
        return httpx.Response(200, json=payload([{"state_ut": "Goa"}], 1))

    with make_client(handler) as c:
        res = c.fetch_all(RID)
    assert attempts["n"] == 3 and len(res.records) == 1


def test_gives_up_after_bounded_retries():
    attempts = {"n": 0}

    def handler(request):
        attempts["n"] += 1
        raise httpx.ConnectTimeout("timed out", request=request)

    with make_client(handler) as c, pytest.raises(DataGovError) as exc:
        c.fetch_all(RID)
    assert attempts["n"] == 3  # 1 + max_retries(2)
    assert exc.value.retryable


def test_auth_failure_is_not_retried_and_hides_key():
    attempts = {"n": 0}

    def handler(request):
        attempts["n"] += 1
        return httpx.Response(403, json={"error": "Key not authorised"})

    with make_client(handler) as c, pytest.raises(DataGovAuthError) as exc:
        c.fetch_all(RID)
    assert attempts["n"] == 1
    assert KEY not in str(exc.value)


def test_network_error_message_is_redacted():
    def handler(request):
        raise httpx.ConnectError(f"failed for {request.url}", request=request)

    with make_client(handler, data_gov_in_max_retries=0) as c, pytest.raises(DataGovError) as exc:
        c.fetch_all(RID)
    assert KEY not in str(exc.value) and "api-key=***" in str(exc.value)


@pytest.mark.parametrize("body,err", [
    ("not json", "not valid JSON"),
    (json.dumps({"status": "ok", "total": 1}), "missing a 'records' list"),
    (json.dumps({"status": "error", "message": "Invalid resource", "records": []}), "Invalid resource"),
    (json.dumps({"status": "ok", "total": "x", "records": []}), "not an integer"),
])
def test_invalid_responses_rejected(body, err):
    with make_client(lambda r: httpx.Response(200, text=body)) as c, pytest.raises(DataGovResponseError) as exc:
        c.fetch_all(RID)
    assert err in str(exc.value)


def test_incomplete_fetch_is_an_error():
    def handler(request):
        off = int(request.url.params["offset"])
        return httpx.Response(200, json=payload([] if off else [{"state_ut": "A"}], 10, off))

    with make_client(handler) as c, pytest.raises(DataGovResponseError, match="Incomplete"):
        c.fetch_all(RID)


def test_404_not_retried():
    with make_client(lambda r: httpx.Response(404)) as c, pytest.raises(DataGovResponseError, match="not found"):
        c.fetch_all(RID)
