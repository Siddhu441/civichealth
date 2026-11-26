from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel

RoleName = Literal["admin", "analyst", "viewer"]


class LoginRequest(BaseModel):
    # Plain string: login only matches an existing account (EmailStr would reject e.g. *.local addresses)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class UserOut(ORMModel):
    id: int
    name: str
    email: str
    role: RoleName
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=256)
    role: RoleName = "viewer"


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    role: RoleName | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=256)
