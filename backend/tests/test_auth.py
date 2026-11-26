"""Authentication, token handling and role-based access."""
from datetime import timedelta

import jwt

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.db.base import utcnow
from app.models import AuditLog


def test_password_hashing():
    h = hash_password("correct-horse-battery")
    assert h != "correct-horse-battery" and verify_password("correct-horse-battery", h)
    assert not verify_password("wrong", h)


def test_login_success_and_me(client, users):
    r = client.post("/api/v1/auth/login", json={"email": "ADMIN@test.local", "password": "correct-horse-battery"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "admin" and "hashed_password" not in body["user"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json()["email"] == "admin@test.local"


def test_login_failure_is_audited(client, users, db):
    r = client.post("/api/v1/auth/login", json={"email": "admin@test.local", "password": "nope"})
    assert r.status_code == 401
    assert db.query(AuditLog).filter_by(action="auth.login", outcome="failure").count() == 1


def test_login_throttling(client, users):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": "viewer@test.local", "password": "bad"})
    r = client.post("/api/v1/auth/login", json={"email": "viewer@test.local", "password": "correct-horse-battery"})
    assert r.status_code == 429


def test_inactive_user_cannot_login(client, users, db):
    users["viewer"].is_active = False
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": "viewer@test.local", "password": "correct-horse-battery"})
    assert r.status_code == 401


def test_expired_and_forged_tokens_rejected(client, users):
    s = get_settings()
    expired = jwt.encode({"sub": str(users["admin"].id), "role": "admin", "exp": utcnow() - timedelta(minutes=1)},
                         s.secret_key, algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    forged = jwt.encode({"sub": str(users["admin"].id), "role": "admin"}, "wrong-secret", algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_role_based_access(client, auth_header, nhm_dataset):
    sync = f"/api/v1/datasets/{nhm_dataset.id}/sync"
    assert client.post(sync).status_code == 401
    assert client.post(sync, headers=auth_header("viewer")).status_code == 403
    assert client.post(sync, headers=auth_header("analyst")).status_code == 403
    assert client.get("/api/v1/admin/users", headers=auth_header("analyst")).status_code == 403
    assert client.get("/api/v1/admin/users", headers=auth_header("admin")).status_code == 200
    assert client.patch("/api/v1/alerts/1", json={"status": "acknowledged"},
                        headers=auth_header("viewer")).status_code == 403


def test_public_read_access_toggle(client, monkeypatch):
    assert client.get("/api/v1/datasets").status_code == 200
    monkeypatch.setattr(get_settings(), "public_read_access", False)
    assert client.get("/api/v1/datasets").status_code == 401


def test_admin_cannot_demote_self(client, auth_header, users):
    r = client.patch(f"/api/v1/admin/users/{users['admin'].id}", json={"role": "viewer"}, headers=auth_header("admin"))
    assert r.status_code == 400


def test_create_user_validation(client, auth_header):
    h = auth_header("admin")
    assert client.post("/api/v1/admin/users", json={"name": "X", "email": "x@example.org", "password": "short"},
                       headers=h).status_code == 422
    r = client.post("/api/v1/admin/users", json={"name": "X", "email": "x@example.org", "password": "long-enough-pw",
                                                 "role": "analyst"}, headers=h)
    assert r.status_code == 201 and r.json()["role"] == "analyst"
    assert client.post("/api/v1/admin/users", json={"name": "X", "email": "X@example.org",
                                                    "password": "long-enough-pw"}, headers=h).status_code == 409
