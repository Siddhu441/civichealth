"""Run dataset synchronization from the command line (also suitable for cron instead of the in-app scheduler).

    python scripts/sync_datasets.py --all                 # every enabled dataset with a resource ID
    python scripts/sync_datasets.py --due                 # only datasets whose next_sync_at has passed
    python scripts/sync_datasets.py --slug fic-2023-24 --force
    python scripts/sync_datasets.py --slug fic-2023-24 --file Downloads/RS_Session_265_AU_1709_A_1.csv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from sqlalchemy import select

from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.models import Dataset
from app.scheduler.jobs import due_dataset_ids
from app.services import ingestion_service


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--all", action="store_true")
    g.add_argument("--due", action="store_true")
    g.add_argument("--slug")
    p.add_argument("--file", type=Path, help="import a downloaded CSV/XLSX instead of calling the API")
    p.add_argument("--force", action="store_true", help="re-process even if the source is unchanged")
    args = p.parse_args()
    configure_logging("INFO")

    with SessionLocal() as db:
        ingestion_service.recover_interrupted_jobs(db)
        if args.slug:
            ds = db.scalar(select(Dataset).where(Dataset.slug == args.slug))
            if ds is None:
                p.error(f"unknown dataset slug '{args.slug}'")
            ids = [ds.id]
        elif args.due:
            ids = due_dataset_ids()
        else:
            ids = list(db.scalars(select(Dataset.id).where(Dataset.is_enabled.is_(True),
                                                           Dataset.resource_id.is_not(None),
                                                           Dataset.is_sample.is_(False))))
    if args.file and len(ids) != 1:
        p.error("--file requires --slug")

    failed = 0
    for dataset_id in ids:
        file = (args.file.read_bytes(), args.file.name) if args.file else None
        try:
            job = ingestion_service.run_sync(dataset_id, "upload" if file else "cli", SessionLocal,
                                             file=file, force=args.force)
        except ingestion_service.SyncInProgress as exc:
            print(f"[skip] dataset {dataset_id}: {exc}")
            continue
        with SessionLocal() as db:
            ingestion_service.audit_sync(db, job)
        print(f"[{job.status:>11}] {job.dataset.name[:70] if job.dataset else dataset_id}: fetched={job.records_fetched} "
              f"inserted={job.records_inserted} updated={job.records_updated} unchanged={job.records_unchanged} "
              f"skipped={job.records_skipped} rejected={job.records_rejected}"
              + (f"\n              error: {job.error_summary}" if job.error_summary else ""))
        failed += job.status == "failed"
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
