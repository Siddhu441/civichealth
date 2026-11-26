# Architecture

## Data flow

```
                ┌──────────────┐   httpx, retries, pagination     ┌───────────────────────┐
data.gov.in ───>│ DataGovClient├─────────────┐                    │  ingestion_service    │
                └──────────────┘             ▼                    │  1 acquire DB lock    │
CSV / XLSX ───> etl.extract.extract_from_file ──> ExtractResult ─>│  2 record job         │
                                                                  │  3 change detection   │
                                                                  │  4 transform+validate │
                                                                  │  5 load (1 txn)       │
                                                                  │  6 alerts             │
                                                                  └──────────┬────────────┘
                                                                             ▼
                                MySQL: budget_allocations, expenditures, facility_statistics,
                                       health_facilities, health_indicators, alerts, ...
                                                                             ▼
                           fund_analytics / health_analytics / anomaly_detection (Pandas)
                                                                             ▼
                                    FastAPI routers  /api/v1/*   ──>  React (Axios) dashboard
```

## Backend layout (`backend/app`)

| Package | Responsibility |
|---|---|
| `core/` | settings (`config.py`), logging with secret redaction, password hashing & JWT, auth dependencies/roles |
| `db/` | declarative base, engine/session (READ COMMITTED on MySQL), idempotent bootstrap `init_db.py` |
| `models/` | SQLAlchemy models; `provenance.py` holds the shared provenance columns |
| `schemas/` | Pydantic request/response models |
| `services/data_gov_client.py` | the only code that talks to data.gov.in |
| `services/dataset_catalog.py` | verified resource definitions seeded by `init_db` |
| `services/dataset_discovery.py` | inspect resources via the API, seed catalog |
| `etl/extract.py · transform.py · profiles.py · validators.py · load.py` | the pipeline stages |
| `services/ingestion_service.py` | orchestration, locking, job records, recovery |
| `services/fund_analytics.py` | pairing + utilization maths |
| `services/anomaly_detection.py` | rule engine and alert upserts |
| `services/health_analytics.py` | indicators, facilities, spending-vs-outcome comparison |
| `services/dashboard_service.py · report_service.py · audit_service.py` | KPIs, exports, audit trail |
| `scheduler/jobs.py` | APScheduler tick job |
| `api/v1/routers/` | HTTP layer only - no business logic |

A separate repository layer was not added: SQLAlchemy 2 `select()` queries live in the services that own them,
which keeps each query next to the logic that interprets it.

## Transform profiles

Government tables differ in layout, so each dataset names a **profile** and `profile_options` (stored in the
`datasets` row, editable by admins):

| Profile | Shape | Used by |
|---|---|---|
| `fy_allocation_expenditure_wide` | one column per (FY [+ period], App/Exp) | NHM nutrition approvals vs expenditure |
| `single_value_amount` | one amount column, fixed FY | NHM central allocation 2021-22 |
| `facility_counts` | one column per facility type / beds / area | RHS 2021-22, NHP 2021 hospitals & beds |
| `indicator_columns` | one column per indicator × population group | FIC 2023-24, IMR / institutional delivery |
| `facility_directory` | one row per facility | NIN facility directory |

Columns are matched on normalized names (`"2022-23 - App"` and the API id `_2022_23___app` both become
`2022_23_app`), so the same profile serves API records and portal CSV downloads.

**Natural keys / dedup** are configurable per target (`profile_options.natural_keys`). The record key is
`sha256(target, region, key fields...)`, unique per dataset. Region + financial year alone is never assumed to be
unique - scheme, category and reporting period are part of the key.

## Cleaning rules

- Region names resolve through a canonical list of States/UTs plus aliases (`Orissa`, `A & N Islands`,
  `Delhi (NCT)`, `Pondicherry`, ...). Pre-2020 *Dadra & Nagar Haveli* and *Daman & Diu* stay separate from the
  merged UT so historical rows are not silently combined. Unknown names are **rejected**, never guessed;
  subtotal rows ("High Focus States", "NE States") are skipped.
- Numbers: Indian digit grouping, `(123)` negatives, trailing footnote markers (warned), `NA` / `-` / blanks → missing.
  Missing values are stored as NULL - never zero-filled.
- Amounts are normalized to **INR crore** (`lakh` × 0.01); original value and unit are kept on every row.
- Exact duplicate rows are skipped; rows with the same natural key but different values are **all** rejected
  (choosing one would silently pick a figure the source itself disagrees on) and raise an alert.
- Dataset-level checks: zero rows, incomplete pagination, drop of > 50 % vs the previous sync (warning),
  sum of States/UTs vs the source's own *Total* row (warning when > 1 % apart).

## Fund analytics

```
Unspent amount   = Allocated budget − Actual expenditure
Utilization (%)  = Actual expenditure ÷ Allocated budget × 100
```

- Pairs are formed only within the same **comparability group** (dataset family / accounting basis), region,
  scheme, financial year and reporting period. A dataset without a group is never paired.
- Allocation = 0 → utilization is undefined (`None`), flagged `zero_allocation` (and
  `expenditure_without_allocation` if spending > 0). Missing inputs → `None` with `missing_*` flags.
- Values > 100 % and negative balances are returned as reported and flagged; nothing is clipped.
- Headline KPIs aggregate complete pairs only and, on the dashboard, full-year periods only.
- National "Total" rows are stored (for validation and indicator context) but excluded from State sums.

## Anomaly rules

All thresholds are environment variables (defaults shown); the live values are exposed at `GET /api/v1/alerts/rules`.

| Rule | Condition | Severity |
|---|---|---|
| `LOW_UTILIZATION` | utilization < `ALERT_LOW_UTILIZATION_PCT` (50) | high if < `ALERT_CRITICAL_LOW_UTILIZATION_PCT` (25), else medium |
| `OVER_UTILIZATION` | utilization > `ALERT_OVER_UTILIZATION_PCT` (100) | medium |
| `NEGATIVE_AMOUNT` | allocation or expenditure < 0 | high |
| `ZERO_ALLOCATION_WITH_EXPENDITURE` | allocation = 0 and expenditure > 0 | medium |
| `YOY_CHANGE` | full-year change vs previous FY ≥ `ALERT_YOY_CHANGE_PCT` (50) | low; medium if ≥ 2× threshold |
| `CONFLICTING_RECORDS` | > 1 comparable record for one key | medium |
| `MISSING_COUNTERPART` | allocation without expenditure or vice versa | low |
| `MISSING_PERIOD` | region absent from a period that ≥ 50 % of regions report | low |
| `INGESTION_REJECTIONS` | rows rejected in the latest sync of a dataset | low / medium |

`ALERT_SKIP_PARTIAL_PERIODS=true` (default) suppresses utilization rules for partial periods such as "up to Q2".
Alerts are upserted by fingerprint, so re-running detection never duplicates them; reviewer status is preserved.
When a condition disappears from the data, an open alert is auto-resolved with an `[auto]` note (and re-opened if it
returns). Wording is deliberately neutral: an alert is a verification signal, never an accusation.

## Scheduling and concurrency

- One APScheduler interval job (`SCHEDULER_TICK_SECONDS`, default 300 s) syncs enabled datasets whose
  `next_sync_at` is due. Each dataset has its own `refresh_interval_minutes` (catalog default: weekly, since these
  sources are one-off publications); otherwise `DATA_REFRESH_INTERVAL`.
- `sync_locks` (one row per dataset, with expiry) prevents overlapping syncs across threads, processes and
  instances. Expired locks are taken over atomically.
- Failures back off 5, 10, 20 … minutes up to `SYNC_FAILURE_BACKOFF_MAX_MINUTES`, never beyond the normal interval.
- Jobs left `running` by a crashed process are marked `interrupted` at startup / each tick. Loads are a single
  transaction, so an interrupted job never leaves partial data and can simply be re-run.
- Alternative deployment: set `SCHEDULER_ENABLED=false` and run `python scripts/sync_datasets.py --due` from cron.

## Security

- Roles: **admin** (sync, import, datasets, users, audit log), **analyst** (alert review, recompute),
  **viewer** (read). Read endpoints for published data are public when `PUBLIC_READ_ACCESS=true`.
- bcrypt (12 rounds), HS256 JWT with expiry, 5 failed logins per email+IP per 15 min → HTTP 429.
- The API key never leaves the backend; httpx/httpcore URL logging is silenced and all log lines pass a redaction
  filter. Job `source_url`s are stored without query strings.
- Non-admin users see a generic message instead of raw sync error details.
- Startup never creates, drops or truncates tables; schema changes go through Alembic.
