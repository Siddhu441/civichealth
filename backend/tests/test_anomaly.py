"""Rule-based anomaly detection: triggers, explanations, idempotency and reviewer status preservation."""
from sqlalchemy import select

from app.core.config import Settings
from app.models import Alert
from app.services.anomaly_detection import run_detection
from app.services.ingestion_service import run_sync
from tests.conftest import NHM_CSV


def _alerts(db):
    return {(a.rule_code, a.region.code if a.region else None, a.financial_year): a
            for a in db.scalars(select(Alert))}


def test_rules_fire_with_explanations(factory, db, nhm_dataset):
    run_sync(nhm_dataset.id, "upload", factory, file=(NHM_CSV.encode(), "nhm.csv"))
    alerts = _alerts(db)
    low = alerts[("LOW_UTILIZATION", "KL", "2023-24")]
    assert low.severity == "high" and low.metric_value == 19.23 and low.threshold_value == 50
    assert "not a finding of wrongdoing" in low.explanation and low.recommended_action
    assert {s["table"] for s in low.source_records} == {"budget_allocations", "expenditures"}
    assert ("LOW_UTILIZATION", "OD", "2022-23") not in alerts  # exactly 50% is not below threshold
    assert alerts[("LOW_UTILIZATION", "AN", "2022-23")].severity == "high"  # 0%
    assert ("OVER_UTILIZATION", "BR", "2023-24") in alerts
    assert ("ZERO_ALLOCATION_WITH_EXPENDITURE", "AN", "2023-24") in alerts
    assert ("YOY_CHANGE", "AN", "2023-24") in alerts  # allocation 0.10 -> 0
    # Partial periods (up to Q2) are skipped for utilization rules by default
    assert not any(k[0] == "LOW_UTILIZATION" and a.reporting_period != "FY" for k, a in alerts.items())
    assert not any("fraud" in a.explanation.lower() and "not" not in a.explanation.lower() for a in alerts.values())


def test_detection_is_idempotent_and_preserves_review(factory, db, nhm_dataset):
    run_sync(nhm_dataset.id, "upload", factory, file=(NHM_CSV.encode(), "nhm.csv"))
    count = db.query(Alert).count()
    a = _alerts(db)[("LOW_UTILIZATION", "KL", "2023-24")]
    a.status = "under_review"
    db.commit()
    run_detection(db)
    db.commit()
    assert db.query(Alert).count() == count
    db.refresh(a)
    assert a.status == "under_review"


def test_thresholds_are_configurable(factory, db, nhm_dataset):
    run_sync(nhm_dataset.id, "upload", factory, file=(NHM_CSV.encode(), "nhm.csv"))
    run_detection(db, Settings(alert_low_utilization_pct=85, alert_critical_low_utilization_pct=10))
    db.commit()
    assert _alerts(db)[("LOW_UTILIZATION", "BR", "2022-23")].status == "open"  # 80% < 85%


def test_resolved_conditions_auto_close(factory, db, nhm_dataset):
    run_sync(nhm_dataset.id, "upload", factory, file=(NHM_CSV.encode(), "nhm.csv"))
    fixed = NHM_CSV.replace("2,Kerala,500.00,450.00,520.00,100.00", "2,Kerala,500.00,450.00,520.00,500.00") \
                   .replace("3505.00", "3905.00")
    run_sync(nhm_dataset.id, "upload", factory, file=(fixed.encode(), "nhm.csv"))
    a = _alerts(db)[("LOW_UTILIZATION", "KL", "2023-24")]
    db.refresh(a)
    assert a.status == "resolved" and a.resolution_note.startswith("[auto]")


def test_allocation_only_sources_do_not_raise_missing_counterpart(factory, db):
    from app.models import Dataset
    ds = db.scalar(select(Dataset).where(Dataset.slug == "nhm-central-allocation-2021-22"))
    csv = "Sl. No.,State/UT,Central Allocation (Rs. in crore)\n1,Bihar,100\n2,Kerala,50\n"
    job = run_sync(ds.id, "upload", factory, file=(csv.encode(), "alloc.csv"))
    assert job.status == "success"
    assert not any(k[0] == "MISSING_COUNTERPART" for k in _alerts(db))
