# CivicHealth — Tracking Government Healthcare Funds to Public Health Impact

CivicHealth collects official data from the **Open Government Data (OGD) Platform India** ([data.gov.in](https://data.gov.in)),
validates and stores it in MySQL, computes fund-utilization analytics and explainable data-quality alerts, and presents
them in a React dashboard for citizens, analysts and policymakers.

```
data.gov.in API ─┐                                   ┌─> Analytics (Pandas) ─> FastAPI /api/v1 ─> React dashboard
CSV/XLSX upload ─┴─> Extract ─> Transform ─> Validate ─> Load (MySQL, idempotent) ─┘        ▲
                       (profiles)   (quarantine)                                  Scheduler (APScheduler + DB locks)
```

| Layer | Stack |
|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, React Router, Axios, Recharts, React Hook Form + Zod, Lucide |
| Backend | Python 3.12, FastAPI, Uvicorn, Pandas, SQLAlchemy 2, Pydantic 2, Alembic, HTTPX, APScheduler, PyMySQL |
| Database | MySQL 8 |
| Tests | Pytest + FastAPI TestClient (backend), Vitest + React Testing Library (frontend) |

## Quick start (local machine)

Prerequisites: Python 3.12, Node 20+, MySQL 8 running locally.

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # (cp on macOS/Linux) then edit: DB_*, SECRET_KEY, INITIAL_ADMIN_*, DATA_GOV_IN_API_KEY
alembic upgrade head              # create / migrate the schema
python -m app.db.init_db          # regions, verified dataset catalog, first admin (idempotent)
uvicorn app.main:app --reload     # http://localhost:8000/docs

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                       # http://localhost:5173  (proxies /api to :8000)
```

Then:
1. Sign in at http://localhost:5173/login with `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD` from `backend/.env`.
2. Open **Data sources** → **Sync from data.gov.in** (needs `DATA_GOV_IN_API_KEY`), or **Import downloaded file**
   with a CSV downloaded from the dataset's data.gov.in page.
3. The dashboard, funds, facilities, health-impact and alerts pages fill from the loaded records.

Check your setup at any time: `python scripts/verify_environment.py` (add `--api` to make one real API call).

### Docker

```bash
copy .env.docker.example .env     # fill in passwords, SECRET_KEY, optional DATA_GOV_IN_API_KEY
docker compose up --build         # app http://localhost:8080 · API http://localhost:8000/docs · MySQL on :3307
```

## Getting a data.gov.in API key

1. Go to <https://data.gov.in> → **Sign Up / Login** (free; email/mobile verification).
2. Open **My Account** → copy your **API key**.
3. Put it in `backend/.env` as `DATA_GOV_IN_API_KEY=...` and restart the backend.
4. Verify: `python scripts/discover_datasets.py --catalog` — prints the live metadata of every catalogued resource.

The key is used only by the backend. It is never sent to the browser, stored in the database, written to logs
(log output is redacted) or returned by any API endpoint. See [docs/api-integration.md](docs/api-integration.md).

## What's included

- **7 verified data.gov.in resources** (NHM approvals vs expenditure, NHM central allocation, RHS facility counts,
  NHP government hospitals & beds, full immunization coverage, IMR / institutional delivery / underweight, and the
  NIN facility directory) — resource IDs, fields and limitations in [docs/dataset-catalog.md](docs/dataset-catalog.md).
- **Ingestion pipeline**: paginated API client with retries/backoff, file import, per-dataset transform profiles,
  region-name normalization, unit conversion to INR crore, quarantine of invalid rows, conflict detection,
  idempotent upserts, change detection, full provenance (resource ID, source row, raw values, job IDs).
- **Fund analytics**: unspent amount and utilization %, only between figures with the same source family, region,
  scheme, financial year and reporting period (comparability groups). Zero/missing allocations never become 0%.
- **Explainable alerts**: low/over-utilization, negative amounts, zero allocation with spending, year-on-year jumps,
  conflicting records, missing counterparts/periods, rejected source rows — each with explanation, source records
  and a verification step; review workflow (acknowledge / under review / resolve / dismiss).
- **Health impact**: indicator views with coverage, and a descriptive spending-vs-outcome comparison with caveats
  (no causal claims; correlation only shown with ≥ 5 regions).
- **Scheduler**: configurable per-dataset intervals, DB-backed locks (safe with multiple instances), bounded
  failure backoff, interrupted-job recovery; the last good data is kept when a refresh fails.
- **Security**: bcrypt password hashing, expiring JWTs, roles (admin / analyst / viewer), login throttling,
  audit log, CORS allow-list, validated inputs, generic 500 responses.
- **Reports**: CSV / Excel exports with per-row source attribution and an "About" sheet.

## Documentation

| Doc | Contents |
|---|---|
| [docs/setup-guide.md](docs/setup-guide.md) | Detailed setup, configuration reference, troubleshooting |
| [docs/architecture.md](docs/architecture.md) | Components, data flow, analytics formulas, alert rules & thresholds |
| [docs/api-integration.md](docs/api-integration.md) | data.gov.in API contract, key handling, discovery & registering resources |
| [docs/dataset-catalog.md](docs/dataset-catalog.md) | Every dataset: publisher, resource ID, fields, period, limitations |
| [docs/database-schema.md](docs/database-schema.md) | Tables, keys, constraints, provenance and dedup design |
| [docs/testing-guide.md](docs/testing-guide.md) | Running tests (SQLite / MySQL / live API) and current results |

REST API reference: run the backend and open **http://localhost:8000/docs** (OpenAPI at `/api/v1/openapi.json`).

## Status and known limitations

- **Live API verified (2026-10-25):** all 7 resources respond to the configured key; datasets 1–6 are synced
  (681 records) and re-syncing creates no duplicates. The NIN facility directory (192,905 rows, ~1,930 API pages)
  is not synced yet - raise `DATA_GOV_IN_MAX_PAGES` before enabling it.
- data.gov.in serves file downloads only through its download form, so files cannot be fetched automatically
  without the API; the import pipeline accepts those files manually.
- Most health datasets on the portal are one-off parliamentary answers (single year / snapshot). Trends over time
  are therefore limited until more periods are registered.
- The NIN facility directory is registered but disabled: its column names are not published in portal metadata.
- A map view is not included: no loaded dataset currently provides verified facility coordinates.
