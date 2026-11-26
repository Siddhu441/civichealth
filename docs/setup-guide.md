# Setup guide

## 1. Prerequisites

- Python 3.12 (3.11+ works), Node.js 20+ (tested with 24), MySQL 8.0+, Git. Docker optional.

## 2. Database

Create the database and an application user (recommended instead of `root`):

```bash
mysql -u root -p < database/init.sql      # edit the password in the file first
```

Then set `DB_USER=civichealth` / `DB_PASSWORD=...` in `backend/.env`, or provide a full
`DATABASE_URL=mysql+pymysql://user:pass@host:3306/civichealth?charset=utf8mb4`.

## 3. Backend

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate     # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # then edit
alembic upgrade head
python -m app.db.init_db
uvicorn app.main:app --reload --port 8000
```

`init_db` inserts the regions, the verified dataset catalog and - only if no admin exists yet - an admin account
from `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD` (≥ 10 characters). It is safe to run repeatedly.

## 4. Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:5173
npm run build          # production bundle in dist/ (serve behind the same origin as /api, see nginx.conf)
```

Frontend configuration (`frontend/.env`, optional): `VITE_API_BASE_URL` (default `/api/v1`) and
`VITE_DEV_PROXY_TARGET` (default `http://localhost:8000`). Never put secrets in frontend env files - they are public.

## 5. Loading data

- **API:** set `DATA_GOV_IN_API_KEY`, then *Data sources → Sync from data.gov.in*, or
  `python scripts/sync_datasets.py --all`. The scheduler refreshes enabled datasets automatically.
- **File:** download the CSV from the dataset page on data.gov.in and import it (UI or
  `python scripts/sync_datasets.py --slug <slug> --file <path>`).
- **Development only:** `python database/seed_dev.py --sample-data` loads clearly labelled synthetic data
  (`--remove-sample-data` removes it); `--accounts` creates analyst/viewer test accounts and prints their passwords.

## 6. Configuration reference (`backend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | development | `production` enforces a non-default `SECRET_KEY` |
| `DATABASE_URL` / `DB_HOST`,`DB_PORT`,`DB_USER`,`DB_PASSWORD`,`DB_NAME` | - | MySQL connection |
| `SECRET_KEY` | change-me | JWT signing key - generate a long random value |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | token lifetime |
| `CORS_ORIGINS` | http://localhost:5173 | comma-separated allowed origins |
| `PUBLIC_READ_ACCESS` | true | allow anonymous read of published data views |
| `INITIAL_ADMIN_EMAIL` / `_PASSWORD` / `_NAME` | - | bootstrap admin |
| `DATA_GOV_IN_API_KEY` | - | data.gov.in key (backend only) |
| `DATA_GOV_IN_PAGE_SIZE`, `_TIMEOUT_SECONDS`, `_MAX_RETRIES`, `_MAX_PAGES`, `_REQUEST_DELAY_SECONDS` | 100, 30, 3, 500, 0.5 | client tuning |
| `SCHEDULER_ENABLED` | true | in-process scheduler |
| `DATA_REFRESH_INTERVAL` | 1440 | default refresh interval (minutes) |
| `SCHEDULER_TICK_SECONDS` | 300 | how often due datasets are checked |
| `SYNC_LOCK_TTL_MINUTES` | 60 | lock expiry / interrupted-job cut-off |
| `SYNC_FAILURE_BACKOFF_MAX_MINUTES` | 720 | max failure backoff |
| `ALERT_*` | see architecture.md | anomaly thresholds |
| `MAX_UPLOAD_MB` | 20 | import size limit |

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Can't connect to MySQL server` | MySQL not running or wrong `DB_HOST`/`DB_PORT`. `python scripts/verify_environment.py` shows the URL in use (password hidden). |
| `Access denied for user` | wrong `DB_USER`/`DB_PASSWORD`, or the user lacks privileges on the schema (`database/init.sql`). |
| `RuntimeError: 'cryptography' package is required` | MySQL 8 `caching_sha2_password`; `pip install -r requirements.txt` includes it. |
| `Table ... doesn't exist` | run `alembic upgrade head`. |
| Sync button returns 503 | `DATA_GOV_IN_API_KEY` is not set on the server; restart after editing `.env`. |
| Sync fails with 401/403 | key invalid/expired, or not authorised for that resource - check *My Account* on data.gov.in. |
| Sync fails "Resource … not found (404)" | wrong resource ID, or the resource was withdrawn - re-check on the portal. |
| Sync fails "Validation failed: …" | the source layout changed; inspect with `discover_datasets.py`, adjust `profile_options`. |
| Many rejected rows | open the job's *Rejected* count in Data sources; add region aliases in `app/utils/regions.py` if the names are valid. |
| Job stuck "running" | the process stopped; it becomes `interrupted` after `SYNC_LOCK_TTL_MINUTES` and can be re-run safely. |
| Login returns 429 | 5 failed attempts in 15 minutes for that email and IP - wait, or restart the backend. |
| Frontend shows "Cannot reach the CivicHealth server" | backend not running on the proxy target (`VITE_DEV_PROXY_TARGET`). |
| Browser CORS error | add the frontend origin to `CORS_ORIGINS` (not needed with the dev proxy or nginx). |
