"""Authentication, session management, account lifecycle, and admin audit routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth_deps import AuthenticatedUser, get_current_user, require_roles
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.middleware import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
)
from app.models.auth import AccountDeletionRequest, ResearcherPatientGrant, UserAccount
from app.models.base import utc_now
from app.models.enums import AuditOutcome, UserRole
from app.schemas.auth import (
    AuditEventResponse,
    AuthTokenResponse,
    DeletionRequestCreate,
    DeletionRequestResponse,
    EmailVerifyRequest,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetResponse,
    RegisterRequest,
    ResearcherGrantCreate,
    RoleUpdateRequest,
    SessionInfo,
    UserSummary,
)
from app.services.audit_service import AuditService
from app.services.auth_service import AuthError, AuthService, IssuedSession

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_summary(user: UserAccount) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        email_verified=user.email_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def _set_auth_cookies(response: Response, issued: IssuedSession, settings: Settings) -> None:
    secure = (
        settings.auth_cookie_secure
        if settings.auth_cookie_secure is not None
        else settings.is_production
    )
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=issued.access_token,
        httponly=True,
        secure=secure,
        samesite=settings.auth_cookie_samesite,
        max_age=issued.expires_in_seconds,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=issued.refresh_token,
        httponly=True,
        secure=secure,
        samesite=settings.auth_cookie_samesite,
        max_age=settings.auth_refresh_token_days * 24 * 60 * 60,
        path="/api/v1/auth",
    )
    # Readable by JS strictly for the double-submit CSRF header.
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=issued.csrf_token,
        httponly=False,
        secure=secure,
        samesite=settings.auth_cookie_samesite,
        max_age=settings.auth_refresh_token_days * 24 * 60 * 60,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/v1/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def _to_token_response(issued: IssuedSession) -> AuthTokenResponse:
    return AuthTokenResponse(
        access_token=issued.access_token,
        expires_in_seconds=issued.expires_in_seconds,
        csrf_token=issued.csrf_token,
        user=_to_user_summary(issued.user),
        verification_token_preview=issued.verification_token_preview,
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    service = AuthService(db, settings)
    try:
        issued = service.register(
            email=payload.email,
            password=payload.password,
            display_name=payload.display_name,
            privacy_policy_accepted=payload.privacy_policy_accepted,
            terms_accepted=payload.terms_accepted,
            medical_data_processing_consent=payload.medical_data_processing_consent,
            consent_version=payload.consent_version,
            user_agent=request.headers.get("user-agent"),
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    _set_auth_cookies(response, issued, settings)
    return _to_token_response(issued)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    service = AuthService(db, settings)
    try:
        issued = service.login(
            email=payload.email,
            password=payload.password,
            user_agent=request.headers.get("user-agent"),
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    _set_auth_cookies(response, issued, settings)
    return _to_token_response(issued)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token.",
        )
    service = AuthService(db, settings)
    try:
        issued = service.refresh(
            refresh_token=raw_refresh,
            user_agent=request.headers.get("user-agent"),
        )
    except AuthError as exc:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    _set_auth_cookies(response, issued, settings)
    return _to_token_response(issued)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    AuthService(db, settings).logout(session_id=current.session_id, user=current.user)
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserSummary)
def get_me(current: AuthenticatedUser = Depends(get_current_user)) -> UserSummary:
    return _to_user_summary(current.user)


@router.get("/sessions", response_model=list[SessionInfo])
def list_sessions(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[SessionInfo]:
    sessions = AuthService(db, settings).list_sessions(current.user.id)
    return [
        SessionInfo(
            id=item.id,
            user_agent_summary=item.user_agent_summary,
            issued_at=item.issued_at,
            expires_at=item.expires_at,
            last_used_at=item.last_used_at,
            revoked_at=item.revoked_at,
            is_current=item.id == current.session_id,
        )
        for item in sessions
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session(
    session_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    try:
        AuthService(db, settings).revoke_session(user=current.user, session_id=session_id)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password/change", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChangeRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    try:
        AuthService(db, settings).change_password(
            user=current.user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            keep_session_id=current.session_id,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password-reset/request", response_model=PasswordResetResponse)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PasswordResetResponse:
    preview = AuthService(db, settings).request_password_reset(email=payload.email)
    return PasswordResetResponse(
        message="If an account matches that email, password reset instructions have been prepared.",
        reset_token_preview=preview,
    )


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    try:
        AuthService(db, settings).confirm_password_reset(
            token=payload.token, new_password=payload.new_password
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/email/verify", response_model=UserSummary)
def verify_email(
    payload: EmailVerifyRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserSummary:
    try:
        user = AuthService(db, settings).verify_email(token=payload.token)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _to_user_summary(user)


@router.post(
    "/account/deletion-requests",
    response_model=DeletionRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_account_deletion(
    payload: DeletionRequestCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DeletionRequestResponse:
    req = AuthService(db, settings).request_deletion(user=current.user, reason=payload.reason)
    return DeletionRequestResponse(
        id=req.id,
        user_id=req.user_id,
        status=req.status,
        reason=req.reason,
        retention_note=req.retention_note,
        created_at=req.created_at,
        completed_at=req.completed_at,
    )


@router.get("/admin/audit-events", response_model=list[AuditEventResponse])
def list_audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    action: str | None = Query(default=None, max_length=100),
    actor_id: str | None = Query(default=None, max_length=64),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    rows = AuditService(db).list_events(limit=limit, action=action, actor_id=actor_id)
    return [
        AuditEventResponse(
            id=row.id,
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            outcome=row.outcome,
            auth_context=row.auth_context,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.patch("/admin/users/{user_id}/role", response_model=UserSummary)
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserSummary:
    target = db.get(UserAccount, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    previous_role = target.role
    target.role = payload.role.value
    db.commit()
    db.refresh(target)
    AuditService(db).record(
        action="admin.role_changed",
        resource_type="user_account",
        resource_id=target.id,
        actor_id=admin.user.id,
        actor_role=admin.role.value,
        outcome=AuditOutcome.SUCCESS,
        auth_context={"previous_role": previous_role, "new_role": target.role},
    )
    return _to_user_summary(target)


@router.post("/admin/researcher-grants", status_code=status.HTTP_201_CREATED)
def create_researcher_grant(
    payload: ResearcherGrantCreate,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    existing = db.scalars(
        select(ResearcherPatientGrant).where(
            ResearcherPatientGrant.researcher_user_id == payload.researcher_user_id,
            ResearcherPatientGrant.patient_profile_id == payload.patient_profile_id,
        )
    ).first()
    if existing:
        existing.revoked_at = None
        existing.purpose = payload.purpose
        existing.granted_by_user_id = admin.user.id
        grant = existing
    else:
        grant = ResearcherPatientGrant(
            researcher_user_id=payload.researcher_user_id,
            patient_profile_id=payload.patient_profile_id,
            granted_by_user_id=admin.user.id,
            purpose=payload.purpose,
        )
        db.add(grant)
    db.commit()
    db.refresh(grant)
    AuditService(db).record(
        action="admin.researcher_grant_created",
        resource_type="researcher_patient_grant",
        resource_id=grant.id,
        actor_id=admin.user.id,
        actor_role=admin.role.value,
        outcome=AuditOutcome.SUCCESS,
        auth_context={"patient_profile_id": payload.patient_profile_id},
    )
    return {"id": grant.id, "status": "ACTIVE"}


@router.get("/account/deletion-requests", response_model=list[DeletionRequestResponse])
def my_deletion_requests(
    current: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DeletionRequestResponse]:
    rows = db.scalars(
        select(AccountDeletionRequest)
        .where(AccountDeletionRequest.user_id == current.user.id)
        .order_by(AccountDeletionRequest.created_at.desc())
    ).all()
    return [
        DeletionRequestResponse(
            id=req.id,
            user_id=req.user_id,
            status=req.status,
            reason=req.reason,
            retention_note=req.retention_note,
            created_at=req.created_at,
            completed_at=req.completed_at,
        )
        for req in rows
    ]
