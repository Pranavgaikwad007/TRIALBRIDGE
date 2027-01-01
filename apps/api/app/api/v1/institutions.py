"""Phase 13: Institution, staff, site, and enquiry API endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.auth_deps import AuthenticatedUser, get_current_user, require_roles
from app.models.enums import (
    InstitutionVerificationStatus,
    UserRole,
)
from app.models.institution import InstitutionSite as _InstitutionSite
from app.schemas.common import PaginatedResponse
from app.schemas.institution import (
    AcceptInvitationRequest,
    EnquiryCreateRequest,
    EnquiryMessageResponse,
    EnquiryRespondRequest,
    EnquiryResponse,
    EnquiryStatusHistoryResponse,
    EnquiryStatusUpdateRequest,
    EnquiryWithdrawRequest,
    InstitutionRegisterRequest,
    InstitutionResponse,
    InstitutionUpdateRequest,
    InstitutionVerificationActionRequest,
    InvitationResponse,
    MembershipResponse,
    SiteAvailabilityHistoryResponse,
    SiteAvailabilityUpdateRequest,
    SiteCreateRequest,
    SiteDetailResponse,
    SiteUpdateRequest,
    StaffInviteRequest,
    StaffRoleUpdateRequest,
)
from app.services.institution_service import InstitutionError, InstitutionService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["institutions"])


def _svc(db: Session = Depends(get_db)) -> InstitutionService:
    return InstitutionService(db)


def _http(err: InstitutionError) -> HTTPException:
    return HTTPException(status_code=err.status_code, detail=str(err))


# ---------------------------------------------------------------------------
# Institution registration and profile
# ---------------------------------------------------------------------------

@router.post(
    "/institutions",
    response_model=InstitutionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new research institution",
)
def register_institution(
    body: InstitutionRegisterRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        institution = svc.register(
            owner_user_id=current.user.id,
            **body.model_dump(),
        )
        db.commit()
        db.refresh(institution)
        return institution
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/institutions/me",
    response_model=InstitutionResponse,
    summary="Get my institution",
)
def get_my_institution(
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        return svc.get_my_institution(current.user.id)
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.patch(
    "/institutions/me",
    response_model=InstitutionResponse,
    summary="Update my institution profile",
)
def update_my_institution(
    body: InstitutionUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        institution = svc.get_my_institution(current.user.id)
        updated = svc.update_profile(
            institution,
            actor_user_id=current.user.id,
            **body.model_dump(exclude_none=True),
        )
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/institutions/{institution_id}",
    response_model=InstitutionResponse,
    summary="Get a specific institution (public summary)",
)
def get_institution(
    institution_id: str,
    svc: InstitutionService = Depends(_svc),
):
    try:
        inst = svc.get_institution(institution_id)
    except InstitutionError as exc:
        raise _http(exc) from exc
    # Public endpoint: only return verified institutions.
    if inst.verification_status != InstitutionVerificationStatus.VERIFIED.value:
        raise HTTPException(status_code=404, detail="Institution not found.")
    return inst


# ---------------------------------------------------------------------------
# Admin institution management
# ---------------------------------------------------------------------------

@router.get(
    "/admin/institutions",
    response_model=PaginatedResponse[InstitutionResponse],
    summary="List all institutions (admin only)",
)
def admin_list_institutions(
    verification_status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    svc: InstitutionService = Depends(_svc),
):
    offset = (page - 1) * page_size
    rows, total = svc.list_institutions(
        verification_status=verification_status, offset=offset, limit=page_size
    )
    total_pages = max(1, (total + page_size - 1) // page_size)
    return PaginatedResponse(
        items=rows, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.post(
    "/admin/institutions/{institution_id}/verify",
    response_model=InstitutionResponse,
    summary="Verify an institution (admin only)",
)
def admin_verify_institution(
    institution_id: str,
    body: InstitutionVerificationActionRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        inst = svc.get_institution(institution_id)
        updated = svc.admin_verify(inst, admin_user_id=current.user.id, note=body.note)
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/admin/institutions/{institution_id}/reject",
    response_model=InstitutionResponse,
    summary="Reject an institution registration (admin only)",
)
def admin_reject_institution(
    institution_id: str,
    body: InstitutionVerificationActionRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        inst = svc.get_institution(institution_id)
        updated = svc.admin_reject(inst, admin_user_id=current.user.id, note=body.note)
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/admin/institutions/{institution_id}/suspend",
    response_model=InstitutionResponse,
    summary="Suspend a verified institution (admin only)",
)
def admin_suspend_institution(
    institution_id: str,
    body: InstitutionVerificationActionRequest,
    current: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        inst = svc.get_institution(institution_id)
        updated = svc.admin_suspend(inst, admin_user_id=current.user.id, note=body.note)
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


# ---------------------------------------------------------------------------
# Staff management
# ---------------------------------------------------------------------------

@router.post(
    "/institutions/me/staff/invite",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a staff member to your institution",
)
def invite_staff(
    body: StaffInviteRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_institution_admin(current.user.id)
        inv, _raw_token = svc.invite_staff(
            institution,
            inviter_user_id=current.user.id,
            invited_email=body.invited_email,
            role=body.role,
        )
        db.commit()
        db.refresh(inv)
        # NOTE: In a real deployment, _raw_token would be emailed to invited_email.
        # It is intentionally NOT returned in the API response (single-use secret).
        return inv
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/institutions/invitations/accept",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Accept an institution staff invitation",
)
def accept_invitation(
    body: AcceptInvitationRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        membership = svc.accept_invitation(
            body.token,
            accepting_user_id=current.user.id,
            accepting_user_email=current.user.email,
        )
        db.commit()
        db.refresh(membership)
        return membership
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/institutions/me/staff",
    response_model=list[MembershipResponse],
    summary="List staff at my institution",
)
def list_staff(
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        return svc.list_staff(institution.id)
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.patch(
    "/institutions/me/staff/{staff_id}",
    response_model=MembershipResponse,
    summary="Update a staff member's role",
)
def update_staff_role(
    staff_id: str,
    body: StaffRoleUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_institution_admin(current.user.id)
        membership = svc.update_staff_role(
            institution,
            membership_id=staff_id,
            new_role=body.role,
            actor_user_id=current.user.id,
        )
        db.commit()
        db.refresh(membership)
        return membership
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.delete(
    "/institutions/me/staff/{staff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke a staff member's membership",
)
def revoke_staff(
    staff_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_institution_admin(current.user.id)
        svc.revoke_staff(institution, membership_id=staff_id, revoker_user_id=current.user.id)
        db.commit()
    except InstitutionError as exc:
        raise _http(exc) from exc


# ---------------------------------------------------------------------------
# Site management
# ---------------------------------------------------------------------------

@router.post(
    "/institutions/me/sites",
    response_model=SiteDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a research site for my institution",
)
def create_site(
    body: SiteCreateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        site = svc.create_site(
            institution,
            actor_user_id=current.user.id,
            **body.model_dump(),
        )
        db.commit()
        db.refresh(site)
        return site
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/institutions/me/sites",
    response_model=list[SiteDetailResponse],
    summary="List research sites at my institution",
)
def list_sites(
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        return svc.list_sites(institution)
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.patch(
    "/institutions/me/sites/{site_id}",
    response_model=SiteDetailResponse,
    summary="Update a research site",
)
def update_site(
    site_id: str,
    body: SiteUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        site = svc.get_site(site_id, institution)
        updated = svc.update_site(
            site, institution, actor_user_id=current.user.id, **body.model_dump(exclude_none=True)
        )
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/sites/{site_id}/availability",
    response_model=SiteDetailResponse,
    summary="Update site availability (authorised staff only)",
)
def update_site_availability(
    site_id: str,
    body: SiteAvailabilityUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        site = svc.get_site(site_id, institution)
        updated = svc.update_site_availability(
            site,
            institution,
            actor_user_id=current.user.id,
            new_status=body.availability_status,
            verification_source=body.verification_source,
            explanation=body.explanation,
        )
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/sites/{site_id}/availability/history",
    response_model=list[SiteAvailabilityHistoryResponse],
    summary="Site availability history",
)
def site_availability_history(
    site_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        site = svc.get_site(site_id, institution)
        return svc.list_site_availability_history(site, institution)
    except InstitutionError as exc:
        raise _http(exc) from exc


# ---------------------------------------------------------------------------
# Enquiries — patient side
# ---------------------------------------------------------------------------

@router.post(
    "/enquiries",
    response_model=EnquiryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a patient-to-centre enquiry",
)
def submit_enquiry(
    body: EnquiryCreateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    # Resolve institution from site.
    site_obj = db.get(_InstitutionSite, body.site_id)
    if not site_obj:
        raise HTTPException(status_code=404, detail="Site not found.")

    try:
        enquiry = svc.create_enquiry(
            patient_user_id=current.user.id,
            patient_profile_id=body.patient_profile_id,
            institution_id=site_obj.institution_id,
            site_id=body.site_id,
            trial_id=body.trial_id,
            preferred_contact_method=body.preferred_contact_method,
            patient_message=body.patient_message,
            consent_given=body.consent_given,
            consent_scope=body.consent_scope,
            consent_purpose=body.consent_purpose,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/patients/me/enquiries",
    response_model=PaginatedResponse[EnquiryResponse],
    summary="List my submitted enquiries",
)
def list_my_enquiries(
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    rows, total = svc.list_patient_enquiries(
        current.user.id,
        status=status_filter,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    return PaginatedResponse(
        items=rows,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get(
    "/enquiries/{enquiry_id}",
    response_model=EnquiryResponse,
    summary="Get a specific enquiry (patient or staff)",
)
def get_enquiry(
    enquiry_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        # Try patient ownership first.
        enquiry = svc._repo.get_enquiry(enquiry_id)
        if not enquiry:
            raise HTTPException(status_code=404, detail="Enquiry not found.")
        # Authorize: patient owns it OR user is active staff at a verified institution.
        if enquiry.patient_user_id == current.user.id:
            return enquiry
        mem = svc.get_active_membership(current.user.id)
        if mem and mem.institution_id == enquiry.institution_id:
            inst = svc.get_institution(mem.institution_id)
            if inst.verification_status == InstitutionVerificationStatus.VERIFIED.value:
                return enquiry
        raise HTTPException(status_code=403, detail="Not authorized.")
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/enquiries/{enquiry_id}/withdraw",
    response_model=EnquiryResponse,
    summary="Withdraw an enquiry",
)
def withdraw_enquiry(
    enquiry_id: str,
    body: EnquiryWithdrawRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        enquiry = svc.get_enquiry_for_patient(enquiry_id, current.user.id)
        updated = svc.withdraw_enquiry(enquiry, patient_user_id=current.user.id)
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/enquiries/{enquiry_id}/messages",
    response_model=list[EnquiryMessageResponse],
    summary="Get messages for an enquiry",
)
def get_enquiry_messages(
    enquiry_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        enquiry = svc._repo.get_enquiry(enquiry_id)
        if not enquiry:
            raise HTTPException(status_code=404, detail="Enquiry not found.")
        is_patient = enquiry.patient_user_id == current.user.id
        is_staff = False
        if not is_patient:
            mem = svc.get_active_membership(current.user.id)
            if mem is not None and mem.institution_id == enquiry.institution_id:
                inst = svc.get_institution(mem.institution_id)
                is_staff = (
                    inst.verification_status == InstitutionVerificationStatus.VERIFIED.value
                )
        if not is_patient and not is_staff:
            raise HTTPException(status_code=403, detail="Not authorized.")
        return svc.get_enquiry_messages(
            enquiry,
            requesting_user_id=current.user.id,
            is_patient=is_patient,
        )
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.get(
    "/enquiries/{enquiry_id}/history",
    response_model=list[EnquiryStatusHistoryResponse],
    summary="Get status history for an enquiry",
)
def get_enquiry_history(
    enquiry_id: str,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    enquiry = svc._repo.get_enquiry(enquiry_id)
    if not enquiry:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    is_patient = enquiry.patient_user_id == current.user.id
    if not is_patient:
        mem = svc.get_active_membership(current.user.id)
        if not mem or mem.institution_id != enquiry.institution_id:
            raise HTTPException(status_code=403, detail="Not authorized.")
        inst = svc.get_institution(mem.institution_id)
        if inst.verification_status != InstitutionVerificationStatus.VERIFIED.value:
            raise HTTPException(status_code=403, detail="Institution is not verified.")
    return svc.get_enquiry_status_history(enquiry_id)


# ---------------------------------------------------------------------------
# Enquiries — institution/staff side
# ---------------------------------------------------------------------------

@router.get(
    "/institutions/me/enquiries",
    response_model=PaginatedResponse[EnquiryResponse],
    summary="List enquiries for my institution",
)
def list_institution_enquiries(
    site_id: str | None = Query(None),
    trial_id: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        if institution.verification_status != InstitutionVerificationStatus.VERIFIED.value:
            raise HTTPException(
                status_code=403,
                detail=(
                    "This institution is not verified. Research features are only "
                    "available to verified institutions."
                ),
            )
        rows, total = svc.list_institution_enquiries(
            institution.id,
            site_id=site_id,
            trial_id=trial_id,
            status=status_filter,
            offset=(page - 1) * page_size,
            limit=page_size,
        )
        return PaginatedResponse(
            items=rows,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, (total + page_size - 1) // page_size),
        )
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.patch(
    "/institutions/me/enquiries/{enquiry_id}/status",
    response_model=EnquiryResponse,
    summary="Update enquiry status (staff only)",
)
def update_enquiry_status(
    enquiry_id: str,
    body: EnquiryStatusUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        enquiry = svc.get_enquiry_for_institution(enquiry_id, institution.id)
        updated = svc.update_enquiry_status(
            enquiry,
            institution,
            actor_user_id=current.user.id,
            new_status=body.new_status,
            note=body.note,
        )
        db.commit()
        db.refresh(updated)
        return updated
    except InstitutionError as exc:
        raise _http(exc) from exc


@router.post(
    "/institutions/me/enquiries/{enquiry_id}/respond",
    response_model=EnquiryMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Send a response to a patient enquiry",
)
def respond_to_enquiry(
    enquiry_id: str,
    body: EnquiryRespondRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    svc: InstitutionService = Depends(_svc),
    db: Session = Depends(get_db),
):
    try:
        _mem, institution = svc.require_active_membership(current.user.id)
        enquiry = svc.get_enquiry_for_institution(enquiry_id, institution.id)
        msg = svc.respond_to_enquiry(
            enquiry,
            institution,
            actor_user_id=current.user.id,
            message_body=body.message,
            visible_to_patient=body.visible_to_patient,
        )
        db.commit()
        db.refresh(msg)
        return msg
    except InstitutionError as exc:
        raise _http(exc) from exc
