"""Inspect data.gov.in resources and optionally register them.

Examples (run from the repository root with the backend virtualenv active):
    python scripts/discover_datasets.py --catalog                      # verify every catalogued resource ID
    python scripts/discover_datasets.py fc770332-1bce-41c1-866e-8236b3830fe4
    python scripts/discover_datasets.py <resource-id> --register --slug my-dataset --category budget \
        --profile single_value_amount --options '{"target":"budget","value_column":{"match":["allocation"]},
        "financial_year":"2023-24","unit":"crore","scheme":"NHM","category":"Central allocation"}'

Find resource IDs on https://data.gov.in: open a dataset (resource) page -> "API" -> the URL contains
/resource/<resource-id>. Requires DATA_GOV_IN_API_KEY in backend/.env.
"""
from __future__ import annotations

import argparse
import json
import sys

import _bootstrap  # noqa: F401

from app.db.session import SessionLocal
from app.models import Dataset
from app.services.data_gov_client import DataGovClient, DataGovError
from app.services.dataset_catalog import VERIFIED_CATALOG
from app.services.dataset_discovery import CATEGORIES, inspect_resource


def show(meta: dict) -> None:
    print(f"\n== {meta['title']}")
    print(f"   resource_id : {meta['resource_id']}")
    print(f"   organisation: {meta['organisation']}")
    print(f"   records     : {meta['total_records']}   updated: {meta['source_updated_at']}")
    for f in meta["fields"]:
        print(f"     - {f['name']!r:60} id={f['id']!r} type={f['type']}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("resource_ids", nargs="*")
    p.add_argument("--catalog", action="store_true", help="inspect all resource IDs in the built-in catalog")
    p.add_argument("--register", action="store_true", help="register the (single) resource as a dataset")
    p.add_argument("--slug")
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--profile")
    p.add_argument("--options", default="{}", help="profile_options JSON")
    p.add_argument("--group", help="comparability group (only for fund datasets)")
    args = p.parse_args()

    ids = list(args.resource_ids)
    if args.catalog:
        ids += [e["resource_id"] for e in VERIFIED_CATALOG if e.get("resource_id")]
    if not ids:
        p.error("give resource IDs or --catalog")

    failures = 0
    metas = []
    with DataGovClient() as client:
        for rid in ids:
            try:
                meta = inspect_resource(client, rid)
                metas.append(meta)
                show(meta)
            except (DataGovError, ValueError) as exc:
                failures += 1
                print(f"\n!! {rid}: {exc}")

    if args.register:
        if len(metas) != 1 or not (args.slug and args.category and args.profile):
            p.error("--register needs exactly one accessible resource plus --slug, --category and --profile")
        m = metas[0]
        with SessionLocal() as db:
            db.add(Dataset(slug=args.slug, name=m["title"] or args.slug, resource_id=m["resource_id"],
                           publisher=", ".join(m["organisation"]) if isinstance(m["organisation"], list) else m["organisation"],
                           source_url=m["source_url"], category=args.category, profile=args.profile,
                           profile_options=json.loads(args.options), comparability_group=args.group,
                           available_fields=[f["name"] for f in m["fields"]], api_status="yes",
                           data_format="JSON via resource API"))
            db.commit()
        print(f"\nRegistered dataset '{args.slug}'. Run: python scripts/sync_datasets.py --slug {args.slug}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
