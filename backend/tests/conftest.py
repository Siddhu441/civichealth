"""Test fixtures. Uses in-memory SQLite by default; set TEST_DATABASE_URL to run against MySQL.

All numeric fixture data below is SYNTHETIC test data shaped like the real data.gov.in resources.
It is not government data.
"""
from __future__ import annotations

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SCHEDULER_ENABLED", "false")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ["DATA_GOV_IN_API_KEY"] = "test-api-key-123"
os.environ["DATA_GOV_IN_REQUEST_DELAY_SECONDS"] = "0"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db, get_session_factory
from app.models import Dataset, User
from app.services.dataset_discovery import seed_catalog
from app.services.ingestion_service import ensure_regions

get_settings.cache_clear()

NHM_CSV = (
    "Sl. No.,State/UT,2022-23 - App,2022-23 - Exp,2023-24 - App,2023-24 - Exp,"
    "2024-25 (up to Q2) - App,2024-25 (up to Q2) - Exp\n"
    "1,Bihar,1000.00,800.00,1200.00,1500.00,1300.00,200.00\n"
    "2,Kerala,500.00,450.00,520.00,100.00,530.00,50.00\n"
    "3,Orissa,\"2,000.00\",1000.00,2100.00,1900.00,2200.00,300.00\n"
    "4,A & N Islands,10.00,0.00,0.00,5.00,12.00,1.00\n"
    "5,Total,3510.00,2250.00,3820.00,3505.00,4042.00,551.00\n"
)


@pytest.fixture()
def engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        eng = create_engine(url, pool_pre_ping=True, isolation_level="READ COMMITTED")  # same as the app engine
        Base.metadata.drop_all(eng)
    else:
        eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    yield eng
    if url:
        Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db(factory):
    s = factory()
    ensure_regions(s)
    seed_catalog(s)
    yield s
    s.close()


@pytest.fixture()
def nhm_dataset(db) -> Dataset:
    from sqlalchemy import select

    return db.scalar(select(Dataset).where(Dataset.slug == "nhm-nutrition-approval-expenditure-2022-25"))


def _make_user(db, email, role, password="correct-horse-battery"):
    u = User(name=role.title(), email=email, hashed_password=hash_password(password), role=role, is_active=True)
    db.add(u)
    db.commit()
    return u


@pytest.fixture()
def users(db):
    return {r: _make_user(db, f"{r}@test.local", r) for r in ("admin", "analyst", "viewer")}


@pytest.fixture()
def client(factory, db):
    from app.api.v1.routers import auth as auth_router
    from app.main import app

    auth_router._failures.clear()  # login throttle state is per-process

    def _get_db():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_session_factory] = lambda: factory
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_header(client, users):
    def _h(role: str) -> dict:
        r = client.post("/api/v1/auth/login", json={"email": f"{role}@test.local", "password": "correct-horse-battery"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _h


@pytest.fixture()
def sqlite_only(engine):
    if engine.dialect.name != "sqlite":
        pytest.skip("SQLite-specific")


def table_count(db, table: str) -> int:
    return db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
