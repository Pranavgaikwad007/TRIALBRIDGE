"""Append-only audit logging service with automatic sensitive-data redaction."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_crypto import redact_sensitive_mapping
from app.models.auth import AuditEvent
from app.models.enums import AuditOutcome


class AuditService:
    """Records security- and privacy-relevant actions safely."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def record(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        actor_id: str | None = None,
        actor_role: str | None = None,
        outcome: AuditOutcome | str = AuditOutcome.SUCCESS,
        auth_context: dict[str, Any] | None = None,
    ) -> AuditEvent:
        safe_context = redact_sensitive_mapping(auth_context or {})
        event = AuditEvent(
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome.value if isinstance(outcome, AuditOutcome) else str(outcome),
            auth_context=safe_context,
        )
        self._db.add(event)
        self._db.commit()
        self._db.refresh(event)
        return event

    def list_events(
        self,
        *,
        limit: int = 100,
        action: str | None = None,
        actor_id: str | None = None,
    ) -> list[AuditEvent]:
        stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit)
        if action:
            stmt = stmt.where(AuditEvent.action == action)
        if actor_id:
            stmt = stmt.where(AuditEvent.actor_id == actor_id)
        return list(self._db.scalars(stmt).all())
