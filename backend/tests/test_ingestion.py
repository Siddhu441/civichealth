"""End-to-end ingestion: file + API paths, idempotency, change detection, failures, locking, recovery."""
from __future__ import annotations

from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.db.base import utcnow
from app.models import BudgetAllocation, Dataset, Expenditure, IngestionJob, RejectedRecord, SyncLock
from app.services import ingestion_service
from app.services.data_gov_client import DataGovClient
from tests.conftest import NHM_CSV, table_count


def sync_file(factory, ds, csv=NHM_CSV, force=False):
    return ingestion_service.run_sync(ds.id, "upload", factory, file=(csv.encode(), "nhm.csv"), force=force)


def test_file_import_loads_records_with_provenance(factory, db, nhm_dataset):
    job = sync_file(factory, nhm_dataset)
    assert job.status == "success", job.error_summary
    assert job.records_fetched == 5
    assert (job.records_inserted, job.records_updated, job.records_rejected) == (30, 0, 0)
    assert table_count(db, "budget_allocations") == 15 and table_count(db, "expenditures") == 15

    row = db.scalar(select(BudgetAllocation).join(BudgetAllocation.region)
                    .where(BudgetAllocation.financial_year == "2022-23", BudgetAllocation.region.has(code="OD")))
    assert float(row.amount_crore) == 20.0  # "2,000.00" lakh -> 20 crore
    assert row.original_value == "2,000.00" and row.original_unit == "lakh"
    assert row.comparability_group == "nhm-nutrition-spip-fmr"
    assert row.raw_record["State/UT"] == "Orissa"
    assert row.first_ingestion_job_id == job.id and "row 3" in row.source_record_ref

    partial = db.scalars(select(Expenditure).where(Expenditure.reporting_period == "up to Q2")).all()
    assert len(partial) == 5 and all(p.is_partial_period for p in partial)

    ds = db.get(Dataset, nhm_dataset.id)
    db.refresh(ds)
    assert ds.sync_status == "success" and ds.last_successful_sync_at and ds.next_sync_at


def test_repeated_sync_is_idempotent(factory, db, nhm_dataset):
    sync_file(factory, nhm_dataset)
    second = sync_file(factory, nhm_dataset)
    assert second.status == "unchanged" and second.records_inserted == 0
    forced = sync_file(factory, nhm_dataset, force=True)
    assert forced.status == "success"
    assert (forced.records_inserted, forced.records_updated, forced.records_unchanged) == (0, 0, 30)
    assert table_count(db, "budget_allocations") == 15  # no duplicates


def test_changed_value_updates_in_place(factory, db, nhm_dataset):
    sync_file(factory, nhm_dataset)
    job = sync_file(factory, nhm_dataset, NHM_CSV.replace("1,Bihar,1000.00", "1,Bihar,1100.00")
                    .replace("5,Total,3510.00", "5,Total,3610.00"))
    assert (job.records_inserted, job.records_updated) == (0, 2)  # Bihar 2022-23 App + the Total row
    row = db.scalar(select(BudgetAllocation).where(BudgetAllocation.financial_year == "2022-23",
                                                   BudgetAllocation.region.has(code="BR")))
    db.refresh(row)
    assert float(row.amount_crore) == 11.0 and row.last_ingestion_job_id == job.id
    assert row.first_ingestion_job_id != job.id


def test_rejected_rows_are_quarantined_and_alerted(factory, db, nhm_dataset):
    csv = NHM_CSV + "6,Atlantis,1,1,1,1,1,1\n7,Kerala,9,9,9,9,9,9\n"
    job = sync_file(factory, nhm_dataset, csv)
    assert job.status == "partial"
    # Atlantis: 1 row; Kerala conflicting duplicate: 6 cells x 2 occurrences
    reasons = [r.reason for r in db.scalars(select(RejectedRecord).where(RejectedRecord.ingestion_job_id == job.id))]
    assert any("Atlantis" in r for r in reasons)
    assert sum("conflicting duplicate" in r for r in reasons) == 12
    assert db.scalar(select(BudgetAllocation).where(BudgetAllocation.region.has(code="KL"))) is None
    from app.models import Alert
    alert = db.scalar(select(Alert).where(Alert.rule_code == "INGESTION_REJECTIONS"))
    assert alert is not None and alert.status == "open"


def test_failed_refresh_preserves_previous_data(factory, db, nhm_dataset):
    sync_file(factory, nhm_dataset)
    bad = sync_file(factory, nhm_dataset, "Sl. No.,Something\n1,2\n")
    assert bad.status == "failed" and "Validation failed" in bad.error_summary
    assert table_count(db, "budget_allocations") == 15
    ds = db.get(Dataset, nhm_dataset.id)
    db.refresh(ds)
    assert ds.sync_status == "failed" and ds.consecutive_failures == 1 and ds.last_successful_sync_at


def test_empty_file_fails(factory, nhm_dataset):
    job = sync_file(factory, nhm_dataset, "State/UT,2022-23 - App\n")
    assert job.status == "failed" and "no rows" in job.error_summary


def _api_settings():
    return Settings(data_gov_in_api_key="k-123", data_gov_in_page_size=3, data_gov_in_request_delay_seconds=0,
                    data_gov_in_max_retries=0, scheduler_enabled=False)


def _api_handler(records):
    fields = [{"id": "sl__no_", "name": "Sl. No."}, {"id": "state_ut", "name": "State/UT"},
              {"id": "_2022_23___app", "name": "2022-23 - App"}, {"id": "_2022_23___exp", "name": "2022-23 - Exp"}]

    def handler(request: httpx.Request):
        off, lim = int(request.url.params["offset"]), int(request.url.params["limit"])
        return httpx.Response(200, json={"status": "ok", "total": len(records), "count": lim, "offset": off,
                                         "updated": 1735638467, "title": "NHM", "field": fields,
                                         "records": records[off:off + lim]})
    return handler


API_RECORDS = [{"sl__no_": str(i), "state_ut": s, "_2022_23___app": a, "_2022_23___exp": e}
               for i, (s, a, e) in enumerate([("Bihar", "100", "40"), ("Goa", "10", "9"), ("Kerala", "50", "50"),
                                              ("Punjab", "20", "1")], 1)]


def test_api_sync_end_to_end(factory, db, nhm_dataset):
    settings = _api_settings()
    client_factory = lambda: DataGovClient(settings=settings, transport=httpx.MockTransport(_api_handler(API_RECORDS)),
                                           sleep=lambda s: None)
    job = ingestion_service.run_sync(nhm_dataset.id, "manual", factory, client_factory=client_factory, settings=settings)
    assert job.status == "success", job.error_summary
    assert job.source_type == "api" and job.pages_fetched == 2 and job.http_status == 200
    assert "k-123" not in (job.source_url or "") and job.source_url.endswith(nhm_dataset.resource_id)
    assert job.source_updated_at is not None
    assert job.records_inserted == 8
    ds = db.get(Dataset, nhm_dataset.id)
    db.refresh(ds)
    assert ds.api_status == "yes" and ds.available_fields[1] == "State/UT"
    again = ingestion_service.run_sync(nhm_dataset.id, "scheduled", factory, client_factory=client_factory,
                                       settings=settings)
    assert again.status == "unchanged"


def test_api_failure_is_recorded_not_reported_as_success(factory, db, nhm_dataset):
    settings = _api_settings()
    client_factory = lambda: DataGovClient(settings=settings, transport=httpx.MockTransport(
        lambda r: httpx.Response(403, json={"error": "Key not authorised"})), sleep=lambda s: None)
    job = ingestion_service.run_sync(nhm_dataset.id, "manual", factory, client_factory=client_factory, settings=settings)
    assert job.status == "failed" and job.http_status == 403 and "k-123" not in job.error_summary
    assert table_count(db, "budget_allocations") == 0


def test_lock_prevents_overlapping_syncs(factory, db, nhm_dataset):
    assert ingestion_service.acquire_lock(factory, nhm_dataset.id, 60, owner="other-host:1")
    with pytest.raises(ingestion_service.SyncInProgress):
        sync_file(factory, nhm_dataset)
    assert table_count(db, "ingestion_jobs") == 0
    # expired locks can be taken over
    lock = db.get(SyncLock, nhm_dataset.id)
    lock.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert sync_file(factory, nhm_dataset).status == "success"
    db.expire_all()
    assert db.scalar(select(SyncLock)) is None  # released after the run


def test_interrupted_jobs_are_recovered(db, nhm_dataset):
    old = utcnow() - timedelta(hours=3)
    db.add(IngestionJob(dataset_id=nhm_dataset.id, trigger="scheduled", source_type="api", status="running",
                        started_at=old, heartbeat_at=old))
    db.commit()
    assert ingestion_service.recover_interrupted_jobs(db) == 1
    assert db.scalar(select(IngestionJob.status)) == "interrupted"
