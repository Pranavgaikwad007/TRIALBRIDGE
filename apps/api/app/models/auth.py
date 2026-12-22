"""ORM models for authentication, RBAC, consent, audit logging, and privacy.

Design principles (Phase 08):
- Plain-text passwords, raw refresh tokens, reset tokens, and email verification
  tokens are NEVER stored — only Argon2id password hashes and SHA-256 digests.
- Consent purposes are stored independently with version, timestamp, and
  withdrawal state so history is immutable and auditable.
- Audit events record actor, action, resource, outcome, and authorization
  context — never passwords, tokens, or complete medical records.
- Researcher access to patient records requires an explicit, revocable
  ``ResearcherPatientGrant`` tied to active consent; no role gets blanket
  access to all patients.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, generate_uuid, utc_now
from app.models.enums import (
    AuditOutcome,
    DeletionRequestStatus,
    UserRole,
)


class UserAccount(Base, TimestampMixin):
    """Registered TrialBridge user account."""

    __tablename__ = "user_accounts"
    __table_args__ = (
        UniqueConstraint("email_normalized", name="uq_user_accounts_email"),
        Index("ix_user_accounts_role", "role"),
        Index("ix_user_accounts_is_active", "is_active"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # Argon2id hash (never plain text).
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)

    role: Mapped[str] = mapped_column(
        String(40), default=UserRole.PATIENT.value, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    password_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    failed_login_attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    sessions: Mapped[list[AuthSession]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class AuthSession(Base, TimestampMixin):
    """Server-side session backing refresh-token rotation and revocation.

    Only the SHA-256 hash of the opaque refresh token is stored. Rotating a
    refresh token revokes the old hash and issues a new one in the same
    ``token_family_id``; re-use of a rotated token revokes the entire family.
    """

    __tablename__ = "auth_sessions"
    __table_args__ = (
        UniqueConstraint("refresh_token_hash", name="uq_auth_sessions_token_hash"),
        Index("ix_auth_sessions_user_id", "user_id"),
        Index("ix_auth_sessions_family_id", "token_family_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    token_family_id: Mapped[str] = mapped_column(String(36), nullable=False, default=generate_uuid)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Coarse session metadata for user review (no raw IPs stored unnecessarily).
    user_agent_summary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revocation_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)

    user: Mapped[UserAccount] = relationship(back_populates="sessions")


class OneTimeToken(Base, TimestampMixin):
    """Hashed single-use token for password resets and email verification."""

    __tablename__ = "one_time_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_one_time_tokens_hash"),
        Index("ix_one_time_tokens_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class ConsentRecord(Base):
    """Append-only record of a user's consent grant or withdrawal.

    Each row captures one independent purpose, its policy version, and whether
    it was granted or withdrawn — preserving full auditable history.
    """

    __tablename__ = "consent_records"
    __table_args__ = (
        Index("ix_consent_records_user_purpose", "user_id", "purpose"),
        Index("ix_consent_records_recorded_at", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(String(60), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ResearcherPatientGrant(Base, TimestampMixin):
    """Explicit, revocable authorization allowing a researcher to view a profile.

    A ``CLINICAL_RESEARCHER`` never gains automatic access to all patients; they
    may only read a specific profile when an active grant exists.
    """

    __tablename__ = "researcher_patient_grants"
    __table_args__ = (
        UniqueConstraint(
            "researcher_user_id", "patient_profile_id", name="uq_researcher_patient_grant"
        ),
        Index("ix_researcher_grants_patient", "patient_profile_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    researcher_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    patient_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    granted_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    purpose: Mapped[str] = mapped_column(String(200), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AuditEvent(Base):
    """Append-only audit trail for security- and privacy-relevant actions.

    Never stores passwords, tokens, raw medical facts, or unnecessary PII.
    """

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_actor", "actor_id"),
        Index("ix_audit_events_action", "action"),
        Index("ix_audit_events_resource", "resource_type", "resource_id"),
        Index("ix_audit_events_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(60), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(
        String(20), default=AuditOutcome.SUCCESS.value, nullable=False
    )
    auth_context: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AccountDeletionRequest(Base, TimestampMixin):
    """Controlled account deletion workflow honoring retention obligations."""

    __tablename__ = "account_deletion_requests"
    __table_args__ = (
        Index("ix_deletion_requests_user", "user_id"),
        Index("ix_deletion_requests_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=DeletionRequestStatus.PENDING.value, nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    retention_note: Mapped[str] = mapped_column(
        Text,
        default=(
            "Audit logs and records subject to legal retention obligations are "
            "retained in de-identified form."
        ),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
