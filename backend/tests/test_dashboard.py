"""Dashboard and read endpoints: empty states, KPIs from real queries, sync endpoint behaviour, reports."""
import io

import pandas as pd
import pytest

from app.core.config import get_settings
from tests.conftest import NHM_CSV

RHS_CSV = ("State/UT,Sub-Health Centres (SHCs),Primary Health Centres (PHCs),District Hospitals\n"
           "Bihar,100,20,5\nKerala,50,10,2\nAll India,150,30,7\n")
FIC_CSV = "State/UT,2023-24\nBihar,90.5\nKerala,108.2\nOrissa,NA\nGoa,95\n"


def test_health_endpoint(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"
    assert "test-api-key" not in r.text


def test_empty_dashboard_has_no_fabricated_figures(client):
    s = client.get("/api/v1/dashboard/summary").json()
    assert s["total_allocation_crore"] is None and s["utilization_pct"] is None
    assert s["regions_covered"] == 0 and s["active_alerts"] == 0 and s["latest_sync"] is None
    assert s["datasets_total"] == 7 and s["datasets_synced"] == 0


def _import(client, h, ds_id, csv, name="data.csv"):
    r = client.post(f"/api/v1/datasets/{ds_id}/import", headers=h, files={"file": (name, csv.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def _ds(client, slug):
    return next(d for d in client.get("/api/v1/datasets").json() if d["slug"] == slug)


def test_dashboard_kpis_after_import(client, auth_header):
    h = auth_header("admin")
    job = _import(client, h, _ds(client, "nhm-nutrition-approval-expenditure-2022-25")["id"], NHM_CSV)
    assert job["status"] == "success" and job["records_inserted"] == 30
    _import(client, h, _ds(client, "rhs-2021-22-phc-shc-district-hospitals")["id"], RHS_CSV)
    s = client.get("/api/v1/dashboard/summary").json()
    assert s["total_allocation_crore"] == pytest.approx(73.3)
    assert s["utilization_pct"] == pytest.approx(78.51)
    assert s["regions_covered"] == 4
    assert s["active_alerts"] > 0 and s["latest_sync"]["dataset_name"]
    rhs = s["facilities"]["aggregate_by_dataset"][0]
    assert rhs["total"] == 187  # 150 + 30 + 7 from States (All India row excluded)

    regions = client.get("/api/v1/funds/regions", params={"financial_year": "2023-24"}).json()
    assert {r["region_code"] for r in regions} == {"BR", "KL", "OD", "AN"}
    assert client.get("/api/v1/funds/summary", params={"financial_year": "bad"}).status_code == 422

    jobs = client.get("/api/v1/ingestion-jobs").json()
    assert jobs["total"] == 2


def test_indicator_import_and_comparison(client, auth_header):
    h = auth_header("admin")
    _import(client, h, _ds(client, "nhm-nutrition-approval-expenditure-2022-25")["id"], NHM_CSV)
    job = _import(client, h, _ds(client, "fic-2023-24")["id"], FIC_CSV)
    assert job["status"] == "success" and any("exceeds 100%" in w for w in job["warnings"])
    ind = client.get("/api/v1/health-impact/indicators").json()
    assert ind[0]["indicator_code"] == "FIC" and ind[0]["regions_missing"] == 1
    cmp = client.get("/api/v1/health-impact/comparison",
                     params={"indicator_code": "FIC", "financial_year": "2023-24"}).json()
    assert cmp["n"] == 2 and cmp["pearson_r"] is None
    assert any("do not show that spending caused" in c for c in cmp["caveats"])
    assert "Goa" in cmp["regions_missing_fund_data"]


def test_alert_review_workflow(client, auth_header):
    h = auth_header("admin")
    _import(client, h, _ds(client, "nhm-nutrition-approval-expenditure-2022-25")["id"], NHM_CSV)
    alerts = client.get("/api/v1/alerts", params={"severity": "high"}).json()
    assert alerts["total"] >= 1
    aid = alerts["items"][0]["id"]
    ah = auth_header("analyst")
    assert client.patch(f"/api/v1/alerts/{aid}", json={"status": "resolved"}, headers=ah).status_code == 422
    r = client.patch(f"/api/v1/alerts/{aid}", json={"status": "resolved", "note": "Verified with FMR"}, headers=ah)
    assert r.status_code == 200 and r.json()["status"] == "resolved"


def test_sync_endpoint_requires_api_key(client, auth_header, monkeypatch):
    ds = _ds(client, "nhm-nutrition-approval-expenditure-2022-25")
    monkeypatch.setattr(get_settings(), "data_gov_in_api_key", "")
    r = client.post(f"/api/v1/datasets/{ds['id']}/sync", headers=auth_header("admin"))
    assert r.status_code == 503 and "DATA_GOV_IN_API_KEY" in r.json()["detail"]


def test_non_admin_job_errors_hidden(client, auth_header):
    h = auth_header("admin")
    _import(client, h, _ds(client, "fic-2023-24")["id"], "foo,bar\n1,2\n")
    public = client.get("/api/v1/ingestion-jobs").json()["items"][0]
    assert public["status"] == "failed" and "administrators" in public["error_summary"]
    admin = client.get("/api/v1/ingestion-jobs", headers=h).json()["items"][0]
    assert "Validation failed" in admin["error_summary"]


def test_report_exports(client, auth_header):
    _import(client, auth_header("admin"), _ds(client, "nhm-nutrition-approval-expenditure-2022-25")["id"], NHM_CSV)
    r = client.get("/api/v1/reports/export", params={"kind": "fund_utilization", "format": "csv",
                                                     "financial_year": "2022-23"})
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    df = pd.read_csv(io.BytesIO(r.content))
    assert len(df) == 4 and {"allocation_resource_id", "allocation_source_ref", "utilization_pct"} <= set(df.columns)
    x = client.get("/api/v1/reports/export", params={"kind": "alerts", "format": "xlsx"})
    assert x.status_code == 200
    sheets = pd.read_excel(io.BytesIO(x.content), sheet_name=None)
    assert set(sheets) == {"Data", "About"} and "data.gov.in" in " ".join(sheets["About"]["Value"].astype(str))
    assert client.get("/api/v1/reports/export", params={"kind": "nope"}).status_code == 400


def test_openapi_schema_generates(client):
    spec = client.get("/api/v1/openapi.json").json()
    for path in ["/api/v1/health", "/api/v1/auth/login", "/api/v1/dashboard/summary", "/api/v1/datasets",
                 "/api/v1/datasets/{dataset_id}", "/api/v1/datasets/{dataset_id}/sync", "/api/v1/ingestion-jobs",
                 "/api/v1/funds/summary", "/api/v1/funds/regions", "/api/v1/facilities",
                 "/api/v1/health-impact/indicators", "/api/v1/alerts", "/api/v1/reports/export"]:
        assert path in spec["paths"], path
