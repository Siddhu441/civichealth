"""Authentication dependencies and role-based access control."""
from __future__ import annotations

from enum import Enum

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User


class Role(str, Enum):
    ADMIN = "admin"  # manage datasets, run syncs, manage users
    ANALYST = "analyst"  # review alerts, export reports
    VIEWER = "viewer"  # read-only


_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)
) -> User | None:
    if creds is None:
        return None
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired", headers={"WWW-Authenticate": "Bearer"})
    except jwt.PyJWTError:
        raise _UNAUTHORIZED
    user = db.get(User, int(payload.get("sub", 0) or 0))
    if user is None or not user.is_active:
        raise _UNAUTHORIZED
    return user


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise _UNAUTHORIZED
    return user


def read_access(user: User | None = Depends(get_optional_user)) -> User | None:
    """Read endpoints for published data: public when PUBLIC_READ_ACCESS=true, otherwise login required."""
    if user is None and not get_settings().public_read_access:
        raise _UNAUTHORIZED
    return user


def require_roles(*roles: Role):
    allowed = {r.value for r in roles}

    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return _dep


require_admin = require_roles(Role.ADMIN)
require_analyst = require_roles(Role.ADMIN, Role.ANALYST)
