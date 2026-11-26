from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models import User
from app.schemas.auth import LoginRequest, TokenResponse, UserOut
from app.services import audit_service

router = APIRouter(prefix="/auth", tags=["auth"])

# Simple in-process brute-force protection: 5 failed attempts per (email, IP) per 15 minutes.
_MAX_FAILURES, _WINDOW = 5, 15 * 60
_failures: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def _throttled(key: str) -> bool:
    now = time.monotonic()
    with _lock:
        q = _failures[key]
        while q and now - q[0] > _WINDOW:
            q.popleft()
        return len(q) >= _MAX_FAILURES


def _record_failure(key: str) -> None:
    with _lock:
        _failures[key].append(time.monotonic())


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    ip = request.client.host if request.client else None
    key = f"{body.email.lower()}|{ip}"
    if _throttled(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again later.")
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user is None or not verify_password(body.password, user.hashed_password) or not user.is_active:
        _record_failure(key)
        audit_service.record(db, "auth.login", outcome="failure", actor_label=body.email.lower(),
                             details={"reason": "invalid credentials or inactive"}, ip_address=ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    with _lock:
        _failures.pop(key, None)
    token, expires_in = create_access_token(str(user.id), user.role)
    audit_service.record(db, "auth.login", actor=user, ip_address=ip)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
