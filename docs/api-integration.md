# data.gov.in API integration

## Contract used

Each data.gov.in *resource* (a single table) that offers an API is served at:

```
GET https://api.data.gov.in/resource/{resource_id}?api-key={KEY}&format=json&offset={n}&limit={m}[&filters[{field}]={value}]
```

CivicHealth sends **only these documented parameters**. The JSON response carries the resource metadata
(`title`, `org`, `field[]` with `id`/`name`/`type`, `updated`, …) plus `total`, `count`, `offset`, `limit` and
`records[]`. (Observed on 2026-10-25 from a public sample request; no other endpoints are used.)

`DataGovClient` (`backend/app/services/data_gov_client.py`):

| Concern | Behaviour |
|---|---|
| Auth | key from `DATA_GOV_IN_API_KEY`; missing key → clear configuration error, no request made |
| Pagination | `offset += len(records)` until `offset >= total`; `DATA_GOV_IN_PAGE_SIZE` (100) per page; `DATA_GOV_IN_MAX_PAGES` guard; incomplete result → error |
| Politeness | `DATA_GOV_IN_REQUEST_DELAY_SECONDS` (0.5 s) between pages |
| Timeouts | `DATA_GOV_IN_TIMEOUT_SECONDS` (30 s) |
| Retries | timeouts, network errors, HTTP 429/500/502/503/504: exponential backoff with jitter, honours `Retry-After`, `DATA_GOV_IN_MAX_RETRIES` (3) |
| Not retried | 401/403 (key problem), 404 (resource), other 4xx |
| Validation | JSON object, `status` ok, `records` is a list of objects, `total` is an integer |
| Change detection | SHA-256 of all records + transform settings, plus the resource's `updated` timestamp |
| Secrecy | the key is never logged, stored, or returned; error messages are redacted (`api-key=***`) |

A sync is reported successful only after the response validated **and** the database transaction committed.

## Getting a key

1. Register at <https://data.gov.in> (Sign Up → verify email/mobile).
2. Log in → **My Account** → copy the API key.
3. `backend/.env`: `DATA_GOV_IN_API_KEY=<your key>` → restart the backend.
4. `python scripts/verify_environment.py --api` makes one metadata request to confirm it works.

Usage limits are set by the portal per key and may change; keep `DATA_GOV_IN_PAGE_SIZE`, the request delay and
dataset refresh intervals conservative. The catalogued datasets are published once and refreshed weekly by default.

## Finding and registering a resource ID

1. Search <https://data.gov.in> (e.g. "State/UT-wise funds NHM", "immunization", "Rural Health Statistics").
2. Open the **resource** (table) page, not just the catalog. The resource ID is the UUID shown in its API tab
   (`/resource/<uuid>`). If the page says the API does not exist, use **Request API** or the file-import route.
3. Inspect it with your key:
   ```bash
   python scripts/discover_datasets.py <resource-id>
   ```
   This prints the title, organisation, record count and every field `name` / `id`.
4. Pick a transform profile that matches the table's shape (see `docs/architecture.md#transform-profiles`) and register:
   ```bash
   python scripts/discover_datasets.py <resource-id> --register --slug nhm-central-release-2024-25 \
     --category budget --profile single_value_amount --group nhm-central-release \
     --options '{"target":"budget","value_column":{"match":["central_release"]},"financial_year":"2024-25","unit":"crore","scheme":"National Health Mission (NHM)","category":"Central release"}'
   python scripts/sync_datasets.py --slug nhm-central-release-2024-25
   ```
   Or use `POST /api/v1/admin/datasets` (admin token). Use the **same `--group`** only for datasets whose
   allocation and expenditure figures share an accounting basis - only then will they be paired.

## When an API is not available

The portal serves file downloads through its download form (direct file URLs return HTTP 403 to scripts). Download
the CSV/XLSX in a browser, then import it through the same validation pipeline:

- UI: **Data sources** → dataset → **Import downloaded file**, or
- CLI: `python scripts/sync_datasets.py --slug <slug> --file path/to/file.csv`, or
- API: `POST /api/v1/datasets/{id}/import` (multipart, admin).

The job is recorded with `source_type=file` and the file name, so provenance stays traceable.

## Verification status (2026-10-25)

- Resource IDs, titles, columns and notes were first read from the public resource pages, then **confirmed with a
  real API key**: all 7 resources return metadata (`scripts/discover_datasets.py --catalog`), and their field names
  match the catalog.
- Live tests (`tests/test_live_api.py`): **2 passed**.
- Real syncs: datasets 1–6 synced from the API (`api_status = yes`), 681 records loaded; a forced re-sync
  produced 0 duplicates (all records `unchanged`).
- Source issues found and handled: two misspelt region names ("Pudducherry", "Andaman and Nicobar Isalnds") are now
  aliases; a negative value (West Bengal, IMR − ST = −26.7) is quarantined as invalid; FIC values above 100 % are
  kept and warned.
- Dataset 7 (NIN facility directory, 192,905 records) is reachable but not synced: at the default page size that is
  ~1,930 requests. Raise `DATA_GOV_IN_MAX_PAGES` (and consider `DATA_GOV_IN_PAGE_SIZE`) before enabling it.
