"""Authentication, RBAC, and ownership-enforcement dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_crypto import decode_access_token
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.middleware import ACCESS_COOKIE_NAME
from app.models.auth import AuthSession, ResearcherPatientGrant, UserAccount
from app.models.base import utc_now
from app.models.enums import ConsentPurpose, UserRole
from app.services.auth_service import AuthError, resolve_jwt_secret
from app.services.consent_service import ConsentService

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user: UserAccount
    session_id: str
    role: UserRole


def _extract_access_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
) -> str | None:
    if credentials and credentials.scheme.lower() == "bearer":
        return credentials.credentials
    return request.cookies.get(ACCESS_COOKIE_NAME)


def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser | None:
    """Resolve the current authenticated user from Bearer header or HttpOnly cookie."""
    token = _extract_access_token(request, credentials)
    if not token:
        return None
    try:
        secret = resolve_jwt_secret(settings)
        payload = decode_access_token(
            token, secret_key=secret, issuer=settings.auth_jwt_issuer
        )
    except (jwt.PyJWTError, AuthError):
        return None

    user_id = payload.get("sub")
    session_id = payload.get("sid")
    if not isinstance(user_id, str) or not isinstance(session_id, str):
        return None

    session = db.get(AuthSession, session_id)
    if session is None or session.user_id != user_id or session.revoked_at is not None:
        return None

    user = db.get(UserAccount, user_id)
    if user is None or not user.is_active:
        return None

    return AuthenticatedUser(
        user=user,
        session_id=session.id,
        role=UserRole(user.role),
    )


def get_current_user(
    current: AuthenticatedUser | None = Depends(get_optional_user),
) -> AuthenticatedUser:
    """Require an authenticated user session."""
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return current


def require_roles(*allowed: UserRole):
    """Build a dependency enforcing backend role-based access control."""

    def _checker(current: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if current.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current

    return _checker


def can_access_patient_profile(
    *,
    db: Session,
    current: AuthenticatedUser,
    owner_user_id: str | None,
    patient_profile_id: str,
) -> bool:
    """Strict ownership and consent-backed researcher access check (prevents IDOR)."""
    if current.role == UserRole.PATIENT:
        return owner_user_id is not None and owner_user_id == current.user.id

    if current.role == UserRole.ADMIN:
        return True

    if current.role == UserRole.CLINICAL_RESEARCHER:
        # Never blanket access: require active grant AND active RESEARCH_SHARING consent.
        if owner_user_id is None:
            return False
        consent = ConsentService(db)
        if not consent.has_active_consent(owner_user_id, ConsentPurpose.RESEARCH_SHARING):
            return False
        grant = db.scalars(
            select(ResearcherPatientGrant).where(
                ResearcherPatientGrant.researcher_user_id == current.user.id,
                ResearcherPatientGrant.patient_profile_id == patient_profile_id,
                ResearcherPatientGrant.revoked_at.is_(None),
            )
        ).first()
        if grant is None:
            return False
        if grant.expires_at is not None:
            exp = (
                grant.expires_at.replace(tzinfo=timezone.utc)
                if grant.expires_at.tzinfo is None
                else grant.expires_at.astimezone(timezone.utc)
            )
            if exp <= utc_now():
                return False
        return True

    return False
