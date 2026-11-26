"""OPTIONAL live integration test against the real data.gov.in API.

Runs only when explicitly enabled:
    LIVE_DATA_GOV_TEST=1 LIVE_DATA_GOV_API_KEY=<your key> pytest tests/test_live_api.py -v
Optionally LIVE_RESOURCE_ID=<uuid> (defaults to the NHM nutrition approval/expenditure resource).
"""
import os

import pytest

from app.core.config import Settings
from app.services.data_gov_client import DataGovClient
from app.services.dataset_discovery import inspect_resource

LIVE = os.environ.get("LIVE_DATA_GOV_TEST") == "1" and os.environ.get("LIVE_DATA_GOV_API_KEY")
pytestmark = pytest.mark.skipif(not LIVE, reason="live data.gov.in test not enabled (set LIVE_DATA_GOV_TEST=1)")

RESOURCE_ID = os.environ.get("LIVE_RESOURCE_ID", "fc770332-1bce-41c1-866e-8236b3830fe4")


def _client():
    return DataGovClient(settings=Settings(data_gov_in_api_key=os.environ["LIVE_DATA_GOV_API_KEY"],
                                           data_gov_in_page_size=10))


def test_live_metadata():
    with _client() as c:
        meta = inspect_resource(c, RESOURCE_ID)
    assert meta["title"] and meta["fields"]


def test_live_fetch_all_records():
    with _client() as c:
        res = c.fetch_all(RESOURCE_ID)
    assert res.http_status == 200 and len(res.records) == res.total > 0
