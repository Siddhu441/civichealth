# Testing guide

## Backend (pytest)

```bash
cd backend
.venv\Scripts\activate
pytest -q                                                   # in-memory SQLite (fast)
set TEST_DATABASE_URL=mysql+pymysql://root:PASS@localhost:3306/civichealth_test?charset=utf8mb4
pytest -q                                                   # same suite on MySQL (database must exist; tables are created/dropped)
```

> Never point `TEST_DATABASE_URL` at the application database: the suite drops all tables in that database.

| File | Covers |
|---|---|
| `test_api_client.py` | key required, documented params only, pagination, retries/backoff, bounded give-up, 403/404 not retried, invalid payloads, incomplete fetch, key redaction |
| `test_cleaning.py` | column/FY/period/number parsing, unit conversion, region aliases, unknown regions rejected, group rows skipped, missing ≠ zero, duplicate/conflict handling |
| `test_ingestion.py` | file + API end-to-end, provenance, idempotent re-sync, change detection, in-place updates, quarantine + alert, failed refresh keeps data, lock contention/takeover, interrupted-job recovery |
| `test_fund_analytics.py` | utilization/unspent against known inputs (incl. zero, missing, negative, > 100 %), comparability rules, conflicts, summary totals |
| `test_anomaly.py` | rule triggers & wording, idempotency, reviewer status preserved, configurable thresholds, auto-resolution |
| `test_auth.py` | hashing, login, audit of failures, throttling, inactive users, expired/forged tokens, role access, public-read toggle, user admin |
| `test_dashboard.py` | health, empty states, KPIs from data, indicator import & comparison caveats, alert review, 503 without key, error-detail hiding, CSV/XLSX exports, OpenAPI paths |
| `test_live_api.py` | **optional** live call to data.gov.in (skipped unless enabled) |

### Live API test (optional)

```bash
set LIVE_DATA_GOV_TEST=1
set LIVE_DATA_GOV_API_KEY=<your key>
pytest tests/test_live_api.py -v            # optional: set LIVE_RESOURCE_ID=<uuid>
```

## Frontend (Vitest + React Testing Library)

```bash
cd frontend
npm test            # vitest run
npm run typecheck
npm run build
```

Covers dashboard loading / error / empty / data states and the sample-data banner, state components, login form
validation and server errors, table sorting (missing values last) and number formatting.

## Results recorded on 2026-10-25 (Windows 11, Python 3.12.3, Node 24.11, MySQL 8.0.44)

| Suite | Result |
|---|---|
| Backend on SQLite | **109 passed, 2 skipped** (the 2 live-API tests; MySQL run below was on the earlier 104-test suite) |
| Backend on MySQL 8.0.44 | **104 passed, 2 skipped** |
| Live data.gov.in tests (real key) | **2 passed** |
| Live sync of 6 datasets + forced re-sync | 681 records loaded; re-sync 0 inserted / 0 duplicates |
| Frontend Vitest | **10 passed** |
| Frontend `tsc` strict typecheck / `vite build` | pass / pass |
| Alembic upgrade → downgrade → upgrade on MySQL | pass; `alembic check` reports no model drift |
| E2E smoke (browser path: Vite proxy → FastAPI → MySQL scratch DB, synthetic fixture CSVs) | 20/20 checks |

The E2E smoke run confirmed: frontend served, health OK, 7 datasets seeded, empty KPIs are null, unauthenticated
sync → 401, sync without key → 503 with guidance, three file imports, idempotent re-import (`unchanged`),
dashboard allocation 73.30 crore / utilization 78.51 %, alerts generated, comparison excludes the zero-allocation
region, XLSX export, OpenAPI with 33 paths, and no API key in any response.

Note for maintainers: with Vitest 2.1.8, calling `mockClear()`/`mockReset()` in `beforeEach` made mocked
rejections surface as unhandled errors, and a never-settling mocked promise kept the worker alive. The Dashboard
tests therefore set an implementation per test and settle every promise.
