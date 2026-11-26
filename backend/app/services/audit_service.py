"""Audit trail for security-relevant and data-changing actions."""
from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, User

logger = logging.getLogger(__name__)


def record(
    db: Session,
    action: str,
    outcome: str = "success",
    actor: User | None = None,
    actor_label: str | None = None,
    resource_type: str | None = None,
    resource_id: object = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> None:
    """Add an audit entry. Failures to audit are logged, never raised into the caller's flow."""
    try:
        db.add(AuditLog(
            actor_user_id=actor.id if actor else None,
            actor_label=actor.email if actor else (actor_label or "system"),
            action=action,
            resource_type=resource_type,
            resource_id=None if resource_id is None else str(resource_id),
            outcome=outcome,
            details=details or {},
            ip_address=ip_address,
        ))
        if commit:
            db.commit()
    except Exception:  # pragma: no cover - defensive
        db.rollback()
        logger.exception("Failed to write audit log for %s", action)
