"""Modular authentication, session rotation, and account lifecycle service."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_crypto import (
    PasswordPolicyError,
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    normalize_email,
    summarize_user_agent,
    validate_password_policy,
    verify_password,
)
from app.core.config import Settings
from app.models.auth import (
    AccountDeletionRequest,
    AuthSession,
    OneTimeToken,
    UserAccount,
)
from app.models.base import utc_now
from app.models.enums import AuditOutcome, ConsentPurpose, UserRole
from app.services.audit_service import AuditService
from app.services.consent_service import ConsentService

PURPOSE_PASSWORD_RESET = "PASSWORD_RESET"
PURPOSE_EMAIL_VERIFY = "EMAIL_VERIFY"

# Fallback ephemeral secret for local dev/test ONLY when AUTH_JWT_SECRET is unset.
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(48)


class AuthError(Exception):
    """Base authentication/account error carrying a safe HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class IssuedSession:
    user: UserAccount
    session: AuthSession
    access_token: str
    refresh_token: str
    csrf_token: str
    expires_in_seconds: int
    verification_token_preview: str | None = None


def resolve_jwt_secret(settings: Settings) -> str:
    """Resolve the JWT signing secret, failing closed in production if unset."""
    if settings.auth_jwt_secret:
        return settings.auth_jwt_secret
    if settings.app_env == "production":
        raise AuthError(
            "Authentication is unavailable until AUTH_JWT_SECRET is configured.",
            status_code=503,
        )
    return _DEV_EPHEMERAL_SECRET


class AuthService:
    """Handles registration, login, refresh rotation, revocation, and resets."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self._db = db
        self._settings = settings
        self._audit = AuditService(db)
        self._consent = ConsentService(db)

    def _mint_session(
        self,
        user: UserAccount,
        *,
        user_agent: str | None = None,
        token_family_id: str | None = None,
        verification_token_preview: str | None = None,
    ) -> IssuedSession:
        raw_refresh = generate_opaque_token(32)
        csrf_token = generate_opaque_token(24)
        now = utc_now()
        session = AuthSession(
            user_id=user.id,
            token_family_id=token_family_id or secrets.token_hex(16),
            refresh_token_hash=hash_token(raw_refresh),
            user_agent_summary=summarize_user_agent(user_agent),
            issued_at=now,
            expires_at=now + timedelta(days=self._settings.auth_refresh_token_days),
            last_used_at=now,
        )
        self._db.add(session)
        self._db.commit()
        self._db.refresh(session)

        access_token = create_access_token(
            subject=user.id,
            role=user.role,
            session_id=session.id,
            secret_key=resolve_jwt_secret(self._settings),
            expires_minutes=self._settings.auth_access_token_minutes,
            issuer=self._settings.auth_jwt_issuer,
        )
        return IssuedSession(
            user=user,
            session=session,
            access_token=access_token,
            refresh_token=raw_refresh,
            csrf_token=csrf_token,
            expires_in_seconds=self._settings.auth_access_token_minutes * 60,
            verification_token_preview=verification_token_preview,
        )

    def _create_one_time_token(self, user_id: str, purpose: str, ttl: timedelta) -> str:
        raw = generate_opaque_token(32)
        token_row = OneTimeToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=utc_now() + ttl,
        )
        self._db.add(token_row)
        self._db.commit()
        return raw

    def _as_aware_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def register(
        self,
        *,
        email: str,
        password: str,
        display_name: str | None = None,
        privacy_policy_accepted: bool = False,
        terms_accepted: bool = False,
        medical_data_processing_consent: bool = False,
        consent_version: str = "2026-12-01",
        user_agent: str | None = None,
    ) -> IssuedSession:
        normalized = normalize_email(email)
        if "@" not in normalized or "." not in normalized.split("@", 1)[-1]:
            raise AuthError("Please provide a valid email address.", status_code=422)

        try:
            validate_password_policy(password, email=normalized)
        except PasswordPolicyError as exc:
            raise AuthError(str(exc), status_code=422) from exc

        existing = self._db.scalars(
            select(UserAccount).where(UserAccount.email_normalized == normalized)
        ).first()
        if existing is not None:
            self._audit.record(
                action="auth.register",
                resource_type="user_account",
                outcome=AuditOutcome.FAILURE,
                auth_context={"reason": "duplicate_email"},
            )
            raise AuthError("An account with this email already exists.", status_code=409)

        user = UserAccount(
            email=email.strip(),
            email_normalized=normalized,
            display_name=display_name.strip() if display_name else None,
            password_hash=hash_password(password),
            role=UserRole.PATIENT.value,  # Always least-privileged on self-registration.
            is_active=True,
            email_verified=False,
        )
        self._db.add(user)
        self._db.commit()
        self._db.refresh(user)

        # Record each independent consent purpose separately.
        self._consent.record(
            user_id=user.id,
            purpose=ConsentPurpose.PRIVACY_POLICY,
            granted=bool(privacy_policy_accepted),
            version=consent_version,
        )
        self._consent.record(
            user_id=user.id,
            purpose=ConsentPurpose.TERMS_OF_SERVICE,
            granted=bool(terms_accepted),
            version=consent_version,
        )
        self._consent.record(
            user_id=user.id,
            purpose=ConsentPurpose.MEDICAL_DATA_PROCESSING,
            granted=bool(medical_data_processing_consent),
            version=consent_version,
        )

        raw_verify = self._create_one_time_token(
            user.id,
            PURPOSE_EMAIL_VERIFY,
            timedelta(hours=self._settings.auth_email_verification_hours),
        )
        preview = (
            raw_verify
            if self._settings.auth_expose_dev_tokens and not self._settings.is_production
            else None
        )
        self._audit.record(
            action="auth.register",
            resource_type="user_account",
            resource_id=user.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )
        return self._mint_session(
            user,
            user_agent=user_agent,
            verification_token_preview=preview,
        )

    def login(self, *, email: str, password: str, user_agent: str | None = None) -> IssuedSession:
        normalized = normalize_email(email)
        user = self._db.scalars(
            select(UserAccount).where(UserAccount.email_normalized == normalized)
        ).first()
        now = utc_now()

        if user is None:
            self._audit.record(
                action="auth.login",
                resource_type="user_account",
                outcome=AuditOutcome.FAILURE,
                auth_context={"reason": "invalid_credentials"},
            )
            raise AuthError("Invalid email or password.", status_code=401)

        if not user.is_active:
            self._audit.record(
                action="auth.login",
                resource_type="user_account",
                resource_id=user.id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.DENIED,
                auth_context={"reason": "inactive_account"},
            )
            raise AuthError("This account is not active.", status_code=403)

        if user.locked_until and self._as_aware_utc(user.locked_until) > now:
            self._audit.record(
                action="auth.login",
                resource_type="user_account",
                resource_id=user.id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.DENIED,
                auth_context={"reason": "account_locked"},
            )
            raise AuthError(
                "Account temporarily locked after repeated failed attempts. Please try again later.",
                status_code=429,
            )

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= self._settings.auth_max_failed_logins:
                user.locked_until = now + timedelta(minutes=self._settings.auth_lockout_minutes)
            self._db.commit()
            self._audit.record(
                action="auth.login",
                resource_type="user_account",
                resource_id=user.id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.FAILURE,
                auth_context={"reason": "invalid_credentials"},
            )
            raise AuthError("Invalid email or password.", status_code=401)

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        self._db.commit()

        issued = self._mint_session(user, user_agent=user_agent)
        self._audit.record(
            action="auth.login",
            resource_type="auth_session",
            resource_id=issued.session.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )
        return issued

    def refresh(self, *, refresh_token: str, user_agent: str | None = None) -> IssuedSession:
        token_hash = hash_token(refresh_token)
        session = self._db.scalars(
            select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        ).first()
        now = utc_now()

        if session is None:
            raise AuthError("Invalid refresh token.", status_code=401)

        # Reuse detection: if an already-revoked token is replayed, revoke the entire family.
        if session.revoked_at is not None:
            self._revoke_family(session.token_family_id, reason="refresh_reuse_detected")
            self._audit.record(
                action="auth.refresh_reuse",
                resource_type="auth_session",
                resource_id=session.id,
                actor_id=session.user_id,
                outcome=AuditOutcome.DENIED,
            )
            raise AuthError("Refresh token has been revoked.", status_code=401)

        if self._as_aware_utc(session.expires_at) <= now:
            session.revoked_at = now
            session.revocation_reason = "expired"
            self._db.commit()
            raise AuthError("Session expired. Please sign in again.", status_code=401)

        user = self._db.get(UserAccount, session.user_id)
        if user is None or not user.is_active:
            raise AuthError("Account is no longer active.", status_code=401)

        # Rotate: revoke the old session record and mint a replacement in the same family.
        session.revoked_at = now
        session.revocation_reason = "rotated"
        session.last_used_at = now
        self._db.commit()

        return self._mint_session(
            user,
            user_agent=user_agent or session.user_agent_summary,
            token_family_id=session.token_family_id,
        )

    def _revoke_family(self, family_id: str, *, reason: str) -> None:
        now = utc_now()
        sessions = self._db.scalars(
            select(AuthSession).where(
                AuthSession.token_family_id == family_id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        for item in sessions:
            item.revoked_at = now
            item.revocation_reason = reason
        self._db.commit()

    def logout(self, *, session_id: str | None, user: UserAccount | None) -> None:
        if session_id:
            session = self._db.get(AuthSession, session_id)
            if session and session.revoked_at is None:
                session.revoked_at = utc_now()
                session.revocation_reason = "logout"
                self._db.commit()
        if user:
            self._audit.record(
                action="auth.logout",
                resource_type="auth_session",
                resource_id=session_id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.SUCCESS,
            )

    def list_sessions(self, user_id: str) -> list[AuthSession]:
        stmt = (
            select(AuthSession)
            .where(AuthSession.user_id == user_id)
            .order_by(AuthSession.issued_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def revoke_session(self, *, user: UserAccount, session_id: str) -> None:
        session = self._db.get(AuthSession, session_id)
        if session is None or session.user_id != user.id:
            raise AuthError("Session not found.", status_code=404)
        session.revoked_at = utc_now()
        session.revocation_reason = "user_revoked"
        self._db.commit()
        self._audit.record(
            action="auth.session_revoked",
            resource_type="auth_session",
            resource_id=session.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )

    def change_password(
        self, *, user: UserAccount, current_password: str, new_password: str, keep_session_id: str | None
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            self._audit.record(
                action="auth.password_change",
                resource_type="user_account",
                resource_id=user.id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.FAILURE,
                auth_context={"reason": "invalid_current_password"},
            )
            raise AuthError("Current password is incorrect.", status_code=401)
        try:
            validate_password_policy(new_password, email=user.email_normalized)
        except PasswordPolicyError as exc:
            raise AuthError(str(exc), status_code=422) from exc

        now = utc_now()
        user.password_hash = hash_password(new_password)
        user.password_changed_at = now
        # Revoke all other active sessions.
        sessions = self._db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        for item in sessions:
            if item.id != keep_session_id:
                item.revoked_at = now
                item.revocation_reason = "password_changed"
        self._db.commit()
        self._audit.record(
            action="auth.password_change",
            resource_type="user_account",
            resource_id=user.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )

    def request_password_reset(self, *, email: str) -> str | None:
        """Issue a reset token without ever revealing whether the email exists."""
        normalized = normalize_email(email)
        user = self._db.scalars(
            select(UserAccount).where(UserAccount.email_normalized == normalized)
        ).first()
        preview: str | None = None
        if user and user.is_active:
            raw = self._create_one_time_token(
                user.id,
                PURPOSE_PASSWORD_RESET,
                timedelta(minutes=self._settings.auth_password_reset_minutes),
            )
            if self._settings.auth_expose_dev_tokens and not self._settings.is_production:
                preview = raw
            self._audit.record(
                action="auth.password_reset_requested",
                resource_type="user_account",
                resource_id=user.id,
                actor_id=user.id,
                actor_role=user.role,
                outcome=AuditOutcome.SUCCESS,
            )
        else:
            self._audit.record(
                action="auth.password_reset_requested",
                resource_type="user_account",
                outcome=AuditOutcome.SUCCESS,
                auth_context={"account_found": False},
            )
        return preview

    def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        token_hash = hash_token(token)
        row = self._db.scalars(
            select(OneTimeToken).where(
                OneTimeToken.token_hash == token_hash,
                OneTimeToken.purpose == PURPOSE_PASSWORD_RESET,
            )
        ).first()
        now = utc_now()
        if (
            row is None
            or row.consumed_at is not None
            or self._as_aware_utc(row.expires_at) <= now
        ):
            raise AuthError("Invalid or expired password reset token.", status_code=400)

        user = self._db.get(UserAccount, row.user_id)
        if user is None:
            raise AuthError("Invalid or expired password reset token.", status_code=400)

        try:
            validate_password_policy(new_password, email=user.email_normalized)
        except PasswordPolicyError as exc:
            raise AuthError(str(exc), status_code=422) from exc

        row.consumed_at = now
        user.password_hash = hash_password(new_password)
        user.password_changed_at = now
        user.failed_login_attempts = 0
        user.locked_until = None
        # Revoke all existing sessions after a password reset.
        sessions = self._db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        for item in sessions:
            item.revoked_at = now
            item.revocation_reason = "password_reset"
        self._db.commit()
        self._audit.record(
            action="auth.password_reset_confirmed",
            resource_type="user_account",
            resource_id=user.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )

    def verify_email(self, *, token: str) -> UserAccount:
        token_hash = hash_token(token)
        row = self._db.scalars(
            select(OneTimeToken).where(
                OneTimeToken.token_hash == token_hash,
                OneTimeToken.purpose == PURPOSE_EMAIL_VERIFY,
            )
        ).first()
        now = utc_now()
        if (
            row is None
            or row.consumed_at is not None
            or self._as_aware_utc(row.expires_at) <= now
        ):
            raise AuthError("Invalid or expired email verification token.", status_code=400)

        user = self._db.get(UserAccount, row.user_id)
        if user is None:
            raise AuthError("Invalid or expired email verification token.", status_code=400)

        row.consumed_at = now
        user.email_verified = True
        user.email_verified_at = now
        self._db.commit()
        self._db.refresh(user)
        self._audit.record(
            action="auth.email_verified",
            resource_type="user_account",
            resource_id=user.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )
        return user

    def request_deletion(self, *, user: UserAccount, reason: str | None) -> AccountDeletionRequest:
        req = AccountDeletionRequest(
            user_id=user.id,
            reason=reason.strip() if reason else None,
        )
        self._db.add(req)
        self._db.commit()
        self._db.refresh(req)
        self._audit.record(
            action="account.deletion_requested",
            resource_type="user_account",
            resource_id=user.id,
            actor_id=user.id,
            actor_role=user.role,
            outcome=AuditOutcome.SUCCESS,
        )
        return req
