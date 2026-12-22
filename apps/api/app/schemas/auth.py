"""Pydantic schemas for authentication, consent, sessions, audit, and privacy."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import AuditOutcome, ConsentPurpose, DeletionRequestStatus, UserRole


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=320)
    password: str = Field(..., min_length=1, max_length=128)
    display_name: str | None = Field(default=None, max_length=160)
    # Independent, explicit consent flags — never bundled into one checkbox.
    privacy_policy_accepted: bool = False
    terms_accepted: bool = False
    medical_data_processing_consent: bool = False
    consent_version: str = Field(default="2026-12-01", max_length=40)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=320)
    password: str = Field(..., min_length=1, max_length=128)


class UserSummary(BaseModel):
    id: str
    email: str
    display_name: str | None
    role: UserRole | str
    is_active: bool
    email_verified: bool
    last_login_at: datetime | None
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    csrf_token: str
    user: UserSummary
    # Only populated when AUTH_EXPOSE_DEV_TOKENS=true in development/test.
    verification_token_preview: str | None = None


class SessionInfo(BaseModel):
    id: str
    user_agent_summary: str | None
    issued_at: datetime
    expires_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    is_current: bool = False


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)


class PasswordResetRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=320)


class PasswordResetResponse(BaseModel):
    message: str
    # Only populated when AUTH_EXPOSE_DEV_TOKENS=true in development/test.
    reset_token_preview: str | None = None


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=1, max_length=128)


class EmailVerifyRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)


class ConsentUpdateRequest(BaseModel):
    purpose: ConsentPurpose
    granted: bool
    version: str = Field(default="2026-12-01", max_length=40)


class ConsentRecordResponse(BaseModel):
    id: str
    purpose: ConsentPurpose | str
    version: str
    granted: bool
    explanation: str | None
    recorded_at: datetime


class ConsentStateSummary(BaseModel):
    purpose: ConsentPurpose | str
    granted: bool
    version: str | None
    recorded_at: datetime | None
    explanation: str
    withdrawal_effect: str


class AuditEventResponse(BaseModel):
    id: str
    actor_id: str | None
    actor_role: str | None
    action: str
    resource_type: str
    resource_id: str | None
    outcome: AuditOutcome | str
    auth_context: dict[str, Any]
    created_at: datetime


class DeletionRequestCreate(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class DeletionRequestResponse(BaseModel):
    id: str
    user_id: str
    status: DeletionRequestStatus | str
    reason: str | None
    retention_note: str
    created_at: datetime
    completed_at: datetime | None


class RoleUpdateRequest(BaseModel):
    role: UserRole


class ResearcherGrantCreate(BaseModel):
    researcher_user_id: str = Field(..., min_length=1, max_length=36)
    patient_profile_id: str = Field(..., min_length=1, max_length=36)
    purpose: str = Field(..., min_length=5, max_length=200)
