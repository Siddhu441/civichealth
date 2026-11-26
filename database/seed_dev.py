"""DEVELOPMENT-ONLY seed: test accounts and an explicitly labelled SAMPLE dataset.

    python database/seed_dev.py --accounts            # analyst@/viewer@ test accounts
    python database/seed_dev.py --sample-data         # synthetic fund data so the UI can be explored offline

Safety rules
- Refuses to run when ENVIRONMENT=production.
- Sample data is loaded into a dataset flagged is_sample=True, named "SAMPLE ...", with its own comparability
  group, so it is never paired with real government data. The dashboard shows a banner while it exists.
- Remove it with:  python database/seed_dev.py --remove-sample-data
- The numbers are SYNTHETIC. They are not government data and must not be presented as such.
"""
from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import delete, select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Alert,
    BudgetAllocation,
    Dataset,
    Expenditure,
    IngestionJob,
    RejectedRecord,
    SyncLock,
    User,
)
from app.services import anomaly_detection, ingestion_service  # noqa: E402

SAMPLE_SLUG = "sample-synthetic-fund-data"

SAMPLE_CSV = """State/UT,2022-23 - App,2022-23 - Exp,2023-24 - App,2023-24 - Exp
Andhra Pradesh,52000,41000,55000,47800
Assam,61000,58300,64000,70100
Bihar,98000,61000,101000,79500
Gujarat,47000,45100,49000,46200
Karnataka,50500,39200,52000,50900
Kerala,30500,29800,31000,22100
Madhya Pradesh,88000,80100,90500,85600
Maharashtra,79000,62300,82000,74400
Odisha,57000,52900,60000,58100
Rajasthan,83000,71900,86000,60700
Tamil Nadu,54000,53700,56000,57900
Uttar Pradesh,165000,121000,170000,151000
West Bengal,74000,69800,76500,40200
"""


def seed_accounts() -> None:
    with SessionLocal() as db:
        for role in ("analyst", "viewer"):
            email = f"{role}@civichealth.local"
            if db.scalar(select(User.id).where(User.email == email)):
                print(f"exists: {email}")
                continue
            pw = secrets.token_urlsafe(12)
            db.add(User(name=f"Test {role.title()} (dev)", email=email, hashed_password=hash_password(pw), role=role))
            print(f"created TEST account {email} / {pw}")
        db.commit()


def seed_sample() -> None:
    with SessionLocal() as db:
        ds = db.scalar(select(Dataset).where(Dataset.slug == SAMPLE_SLUG))
        if ds is None:
            ds = Dataset(
                slug=SAMPLE_SLUG, name="SAMPLE - synthetic fund data (NOT government data)",
                publisher="CivicHealth development seed (synthetic)", source_url=None, resource_id=None,
                category="budget_expenditure", profile="fy_allocation_expenditure_wide",
                profile_options={"unit": "lakh", "scheme": "SAMPLE scheme (synthetic)",
                                 "allocation_category": "Sample allocation",
                                 "expenditure_category": "Sample expenditure"},
                comparability_group="sample-synthetic", available_fields=SAMPLE_CSV.splitlines()[0].split(","),
                geographic_granularity="State/UT", reporting_period="FY 2022-23, 2023-24 (synthetic)",
                known_limitations="Synthetic development data. Not published by any government body.",
                api_status="no", is_sample=True, is_enabled=False, data_format="Synthetic CSV",
            )
            db.add(ds)
            db.commit()
        ds_id = ds.id
    job = ingestion_service.run_sync(ds_id, "cli", SessionLocal, file=(SAMPLE_CSV.encode(), "sample.csv"), force=True)
    print(f"sample dataset loaded: status={job.status} inserted={job.records_inserted} updated={job.records_updated}")


def remove_sample() -> None:
    with SessionLocal() as db:
        ds = db.scalar(select(Dataset).where(Dataset.slug == SAMPLE_SLUG, Dataset.is_sample.is_(True)))
        if ds is None:
            print("no sample dataset present")
            return
        for model in (BudgetAllocation, Expenditure):
            db.execute(delete(model).where(model.dataset_id == ds.id))
        job_ids = list(db.scalars(select(IngestionJob.id).where(IngestionJob.dataset_id == ds.id)))
        db.execute(delete(RejectedRecord).where(RejectedRecord.dataset_id == ds.id))
        db.execute(delete(SyncLock).where(SyncLock.dataset_id == ds.id))
        db.execute(delete(IngestionJob).where(IngestionJob.id.in_(job_ids)))
        db.delete(ds)
        db.flush()
        anomaly_detection.run_detection(db)  # auto-resolves alerts that only existed because of sample rows
        db.execute(delete(Alert).where(Alert.scheme == "SAMPLE scheme (synthetic)"))
        db.commit()
        print("sample dataset and its records removed")


if __name__ == "__main__":
    if get_settings().environment == "production":
        sys.exit("Refusing to seed development data in production")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--accounts", action="store_true")
    ap.add_argument("--sample-data", action="store_true")
    ap.add_argument("--remove-sample-data", action="store_true")
    a = ap.parse_args()
    if not (a.accounts or a.sample_data or a.remove_sample_data):
        ap.error("choose --accounts, --sample-data or --remove-sample-data")
    if a.accounts:
        seed_accounts()
    if a.sample_data:
        seed_sample()
    if a.remove_sample_data:
        remove_sample()
