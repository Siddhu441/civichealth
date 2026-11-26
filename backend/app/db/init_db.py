"""Idempotent bootstrap: regions, verified dataset catalog and the initial admin account.

Run after migrations:  python -m app.db.init_db
It only inserts missing rows; it never updates or deletes existing data.
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User
from app.services.dataset_discovery import seed_catalog
from app.services.ingestion_service import ensure_regions

logger = logging.getLogger(__name__)


def ensure_admin(db: Session) -> str | None:
    settings = get_settings()
    if db.scalar(select(User.id).where(User.role == "admin").limit(1)):
        return None
    if not settings.initial_admin_email or not settings.initial_admin_password:
        logger.warning("No admin user exists. Set INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD and re-run init_db.")
        return None
    if len(settings.initial_admin_password) < 10:
        raise ValueError("INITIAL_ADMIN_PASSWORD must be at least 10 characters")
    db.add(User(name=settings.initial_admin_name, email=settings.initial_admin_email.lower(),
                hashed_password=hash_password(settings.initial_admin_password), role="admin", is_active=True))
    db.commit()
    return settings.initial_admin_email


def init(db: Session) -> dict:
    ensure_regions(db)
    added = seed_catalog(db)
    admin = ensure_admin(db)
    return {"datasets_added": added, "admin_created": admin}


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    with SessionLocal() as session:
        print(init(session))
