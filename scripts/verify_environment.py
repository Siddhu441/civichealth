"""Check that the local environment is ready: Python packages, configuration, MySQL, migrations, API key.

    python scripts/verify_environment.py            # offline checks
    python scripts/verify_environment.py --api      # also make one real data.gov.in request
"""
from __future__ import annotations

import argparse
import importlib.util
import sys

import _bootstrap  # noqa: F401

OK, WARN, FAIL = "\033[32mOK\033[0m", "\033[33mWARN\033[0m", "\033[31mFAIL\033[0m"
problems = 0


def check(label: str, fn) -> None:
    global problems
    try:
        status, detail = fn()
    except Exception as exc:  # noqa: BLE001
        status, detail = FAIL, str(exc)
    problems += status == FAIL
    print(f"[{status}] {label}: {detail}")


def packages():
    missing = [m for m in ("fastapi", "sqlalchemy", "alembic", "pandas", "httpx", "pymysql", "apscheduler", "jwt",
                           "bcrypt", "openpyxl") if importlib.util.find_spec(m) is None]
    return (FAIL, f"missing {missing}; run pip install -r backend/requirements.txt") if missing else (OK, "installed")


def python_version():
    v = sys.version_info
    return (OK if v >= (3, 11) else FAIL, f"{v.major}.{v.minor}.{v.micro}")


def config():
    from app.core.config import get_settings

    s = get_settings()
    issues = []
    if s.secret_key in ("change-me", "") or len(s.secret_key) < 32:
        issues.append("SECRET_KEY is weak/default")
    if not s.initial_admin_email:
        issues.append("INITIAL_ADMIN_EMAIL not set")
    return (WARN, "; ".join(issues)) if issues else (OK, f"environment={s.environment}")


def database():
    from sqlalchemy import text

    from app.db.session import engine

    with engine.connect() as c:
        version = c.execute(text("SELECT VERSION()")).scalar()
    return OK, f"connected ({engine.url.render_as_string(hide_password=True)}), server {version}"


def migrations():
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import text

    from app.db.session import engine

    cfg = Config(str(_bootstrap.BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(_bootstrap.BACKEND / "migrations"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    with engine.connect() as c:
        try:
            current = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
        except Exception:
            current = None
    if current == head:
        return OK, f"at head {head}"
    return FAIL, f"database at {current}, head is {head}: run `alembic upgrade head` in backend/"


def api_key():
    from app.core.config import get_settings

    if get_settings().api_key_configured:
        return OK, "DATA_GOV_IN_API_KEY is set (value not shown)"
    return WARN, "DATA_GOV_IN_API_KEY not set - API sync disabled; file import still works"


def live_api():
    from app.services.data_gov_client import DataGovClient
    from app.services.dataset_catalog import VERIFIED_CATALOG

    rid = VERIFIED_CATALOG[0]["resource_id"]
    with DataGovClient() as c:
        meta = c.fetch_metadata(rid)
    return OK, f"fetched metadata for {rid}: '{meta.get('title')}' ({meta.get('total')} records)"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", action="store_true", help="perform one real API request")
    a = ap.parse_args()
    check("Python", python_version)
    check("Packages", packages)
    check("Configuration", config)
    check("MySQL", database)
    check("Migrations", migrations)
    check("data.gov.in key", api_key)
    if a.api:
        check("data.gov.in API", live_api)
    sys.exit(1 if problems else 0)
