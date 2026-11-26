# Database schema (MySQL 8, utf8mb4)

Managed by Alembic (`backend/migrations`). Apply with `alembic upgrade head`; create a new revision after changing
models with `alembic revision --autogenerate -m "..."` and review it before applying (on MySQL, drop tables rather
than FK-backed indexes in `downgrade`). The application never creates or drops tables at startup.

## Tables

| Table | Purpose | Key constraints |
|---|---|---|
| `users` | accounts (bcrypt hash, role, active) | `uq email` |
| `regions` | 36 States/UTs + All India + 2 pre-2020 UTs | `uq code`, `uq name` |
| `datasets` | registered resources, profile, sync state | `uq slug`, `uq resource_id` |
| `ingestion_jobs` | every sync attempt with counts, HTTP status, hashes, warnings, errors | FK dataset (cascade), FK user (set null) |
| `rejected_records` | quarantined source rows with reason and raw values | FK job (cascade) |
| `sync_locks` | one row per dataset currently syncing, with expiry | PK = FK dataset |
| `budget_allocations` | allocations/approvals in INR crore | `uq (dataset_id, record_key)`, FKs region/dataset (restrict) |
| `expenditures` | reported expenditure in INR crore | `uq (dataset_id, record_key)` |
| `facility_statistics` | aggregate facility / bed counts | `uq (dataset_id, record_key)` |
| `health_facilities` | individual facilities | `uq (dataset_id, record_key)` |
| `health_indicators` | indicator values per region/period/group | `uq (dataset_id, record_key)` |
| `alerts` | rule-based signals and review state | `uq fingerprint` |
| `audit_logs` | logins, syncs, imports, admin actions | FK user (set null) |

### Provenance columns (every fact table)

| Column | Meaning |
|---|---|
| `dataset_id` | source dataset (→ resource ID, source URL, publisher) |
| `record_key` | SHA-256 of the configurable natural key - the idempotent upsert key |
| `content_hash` | SHA-256 of canonical values - detects changed records |
| `source_record_ref` | human pointer, e.g. `row 3 / region='Orissa' / column='2022-23 - App'` |
| `raw_record` | the original source row (JSON) exactly as received |
| `first_ingestion_job_id` / `last_ingestion_job_id` | jobs that created / last confirmed the row |
| `original_value`, `original_unit` | (amount tables) value and unit before conversion to crore |

### Fund-specific columns

`scheme`, `budget_category` / `expenditure_category`, `financial_year` (`YYYY-YY`), `reporting_period`
(`FY`, `up to Q2`, …), `is_partial_period`, `comparability_group`, `amount_crore DECIMAL(18,4)`.

### Indexes

Per fact table: `dataset_id`, `region_id`, plus `(region_id, financial_year)` and
`(comparability_group, financial_year)` on fund tables, `(region_id, facility_type)` on facility tables and
`(indicator_code, region_id)` on indicators. Jobs are indexed by `dataset_id` and `status`; alerts by rule,
severity, status and region.

## Ingestion semantics

- **Insert** when `(dataset_id, record_key)` is new; **update** in place when `content_hash` differs (keeps
  `first_ingestion_job_id`); otherwise mark unchanged.
- Rows that disappear from a source are **not deleted** (no destructive ingestion); they keep their last job ID.
- A job's load is one transaction: on any error nothing is written and the previous version remains.
- Isolation level is READ COMMITTED so readers see each committed sync immediately.
