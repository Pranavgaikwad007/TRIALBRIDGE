"""Phase 13: Institution, staff, site and enquiry business logic.

Design constraints enforced here:
- Institutions start PENDING_VERIFICATION; only ADMIN may verify/reject/suspend.
- Suspended/rejected institutions cannot access research features.
- Staff can only belong to one institution at a time.
- Staff can only access their own institution's enquiries and sites.
- Enquiries never duplicate patient contact information.
- Explicit consent is required before an enquiry is submitted.
- All sensitive state changes produce AuditEvent rows.
"""

from __future__ import annotations

import hmac
import logging
from datetime import UTC, timedelta

from sqlalchemy.orm import Session

from app.core.auth_crypto import generate_opaque_token, hash_token, normalize_email
from app.models.auth import UserAccount
from app.models.base import generate_uuid, utc_now
from app.models.eligibility import PatientProfile
from app.models.enums import (
    AuditOutcome,
    EnquiryStatus,
    InstitutionMembershipStatus,
    InstitutionStaffRole,
    InstitutionVerificationStatus,
    SiteAvailabilityStatus,
)
from app.models.institution import (
    EnquiryMessage,
    EnquiryStatusHistory,
    Institution,
    InstitutionInvitation,
    InstitutionMembership,
    InstitutionSite,
    InstitutionVerificationHistory,
    PatientEnquiry,
    SiteAvailabilityHistory,
)
from app.repositories.institution_repository import InstitutionRepository
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)

INVITATION_EXPIRE_HOURS = 72
SITE_STALE_DAYS = 90  # Availability older than this needs revalidation.


class InstitutionError(Exception):
    """Domain error from the institution service."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class InstitutionService:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = InstitutionRepository(db)
        self._audit = AuditService(db)

    # ------------------------------------------------------------------
    # Institution registration and profile
    # ------------------------------------------------------------------

    def register(
        self,
        *,
        owner_user_id: str,
        name: str,
        institution_type: str,
        city: str,
        country: str,
        contact_email: str | None = None,
        contact_phone: str | None = None,
        website: str | None = None,
        address_line1: str | None = None,
        address_line2: str | None = None,
        state: str | None = None,
        postal_code: str | None = None,
        registration_number: str | None = None,
        accreditation_body: str | None = None,
    ) -> Institution:
        # One active institution per user account.
        existing = self._repo.get_by_owner(owner_user_id)
        if existing:
            raise InstitutionError(
                "You already have an institution registration. "
                "Contact support to modify it.",
                status_code=409,
            )
        institution = Institution(
            id=generate_uuid(),
            owner_user_id=owner_user_id,
            name=name.strip(),
            institution_type=institution_type,
            city=city.strip(),
            country=country.strip(),
            contact_email=contact_email,
            contact_phone=contact_phone,
            website=website,
            address_line1=address_line1,
            address_line2=address_line2,
            state=state,
            postal_code=postal_code,
            registration_number=registration_number,
            accreditation_body=accreditation_body,
            verification_status=InstitutionVerificationStatus.PENDING_VERIFICATION.value,
        )
        self._repo.create(institution)

        # The registrant is automatically the INSTITUTION_ADMIN member.
        membership = InstitutionMembership(
            id=generate_uuid(),
            institution_id=institution.id,
            user_id=owner_user_id,
            role=InstitutionStaffRole.INSTITUTION_ADMIN.value,
            status=InstitutionMembershipStatus.ACTIVE.value,
        )
        self._repo.add_membership(membership)

        self._audit.record(
            action="institution.registered",
            resource_type="institution",
            resource_id=institution.id,
            actor_id=owner_user_id,
            actor_role="user",
            outcome=AuditOutcome.SUCCESS,
        )
        logger.info("Institution registered: %s (owner=%s)", institution.id, owner_user_id)
        return institution

    def get_institution(self, institution_id: str) -> Institution:
        inst = self._repo.get_by_id(institution_id)
        if not inst:
            raise InstitutionError("Institution not found.", status_code=404)
        return inst

    def get_my_institution(self, owner_user_id: str) -> Institution:
        inst = self._repo.get_by_owner(owner_user_id)
        if not inst:
            raise InstitutionError(
                "No institution registration found for your account.", status_code=404
            )
        return inst

    def update_profile(
        self,
        institution: Institution,
        *,
        actor_user_id: str,
        **kwargs: object,
    ) -> Institution:
        _ensure_modifiable(institution)
        allowed = {
            "name", "website", "contact_email", "contact_phone",
            "address_line1", "address_line2", "state", "postal_code",
            "registration_number", "accreditation_body",
        }
        for field, value in kwargs.items():
            if field in allowed and value is not None:
                setattr(institution, field, value)
        self._repo.save(institution)
        logger.info("Institution updated: %s by %s", institution.id, actor_user_id)
        return institution

    # ------------------------------------------------------------------
    # Admin verification actions
    # ------------------------------------------------------------------

    def admin_verify(
        self,
        institution: Institution,
        *,
        admin_user_id: str,
        note: str | None = None,
    ) -> Institution:
        _record_verification_change(
            institution=institution,
            new_status=InstitutionVerificationStatus.VERIFIED,
            changed_by=admin_user_id,
            note=note,
            repo=self._repo,
        )
        self._audit.record(
            action="institution.verified",
            resource_type="institution",
            resource_id=institution.id,
            actor_id=admin_user_id,
            actor_role="admin",
            outcome=AuditOutcome.SUCCESS,
        )
        logger.info("Institution VERIFIED: %s by admin %s", institution.id, admin_user_id)
        return institution

    def admin_reject(
        self,
        institution: Institution,
        *,
        admin_user_id: str,
        note: str | None = None,
    ) -> Institution:
        _record_verification_change(
            institution=institution,
            new_status=InstitutionVerificationStatus.REJECTED,
            changed_by=admin_user_id,
            note=note,
            repo=self._repo,
        )
        self._audit.record(
            action="institution.rejected",
            resource_type="institution",
            resource_id=institution.id,
            actor_id=admin_user_id,
            actor_role="admin",
            outcome=AuditOutcome.SUCCESS,
        )
        return institution

    def admin_suspend(
        self,
        institution: Institution,
        *,
        admin_user_id: str,
        note: str | None = None,
    ) -> Institution:
        _record_verification_change(
            institution=institution,
            new_status=InstitutionVerificationStatus.SUSPENDED,
            changed_by=admin_user_id,
            note=note,
            repo=self._repo,
        )
        self._audit.record(
            action="institution.suspended",
            resource_type="institution",
            resource_id=institution.id,
            actor_id=admin_user_id,
            actor_role="admin",
            outcome=AuditOutcome.SUCCESS,
        )
        return institution

    def list_institutions(
        self,
        *,
        verification_status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Institution], int]:
        return self._repo.list_all(
            verification_status=verification_status, offset=offset, limit=limit
        )

    # ------------------------------------------------------------------
    # Staff management
    # ------------------------------------------------------------------

    def invite_staff(
        self,
        institution: Institution,
        *,
        inviter_user_id: str,
        invited_email: str,
        role: str,
    ) -> tuple[InstitutionInvitation, str]:
        """Create an invitation. Returns (invitation, raw_token).

        The raw token is returned ONCE so the caller can email it. It is never
        stored; only its SHA-256 hash is persisted.
        """
        _ensure_verified(institution)
        raw_token = generate_opaque_token(32)
        token_hash = hash_token(raw_token)
        expires_at = utc_now() + timedelta(hours=INVITATION_EXPIRE_HOURS)

        inv = InstitutionInvitation(
            id=generate_uuid(),
            institution_id=institution.id,
            invited_by_user_id=inviter_user_id,
            invited_email=invited_email.strip().lower(),
            role=role,
            token_hash=token_hash,
            status="INVITED",
            expires_at=expires_at,
        )
        self._repo.add_invitation(inv)
        self._audit.record(
            action="institution.staff.invited",
            resource_type="institution_invitation",
            resource_id=inv.id,
            actor_id=inviter_user_id,
            actor_role="institution_admin",
            outcome=AuditOutcome.SUCCESS,
        )
        return inv, raw_token

    def accept_invitation(
        self,
        raw_token: str,
        *,
        accepting_user_id: str,
        accepting_user_email: str | None = None,
    ) -> InstitutionMembership:
        token_hash = hash_token(raw_token)
        inv = self._repo.get_invitation_by_token_hash(token_hash)
        if not inv:
            raise InstitutionError("Invitation not found.", status_code=404)
        if inv.status != "INVITED":
            raise InstitutionError(
                "This invitation has already been used or revoked.", status_code=409
            )
        now = utc_now()
        expires = (
            inv.expires_at.replace(tzinfo=UTC)
            if inv.expires_at.tzinfo is None
            else inv.expires_at
        )
        if expires <= now:
            inv.status = "EXPIRED"
            self._repo.save_invitation(inv)
            raise InstitutionError("This invitation has expired.", status_code=410)

        # Require the institution to remain verified before accepting invitations.
        inst = self.get_institution(inv.institution_id)
        _ensure_verified(inst)

        # Prevent invitation hijacking: accepting user's email must match invited_email.
        resolved_email = accepting_user_email
        if resolved_email is None:
            accepting_user = self._db.get(UserAccount, accepting_user_id)
            resolved_email = accepting_user.email if accepting_user is not None else None
        if not resolved_email or not hmac.compare_digest(
            normalize_email(resolved_email), normalize_email(inv.invited_email)
        ):
            raise InstitutionError(
                "This invitation was issued to a different email address.",
                status_code=403,
            )

        # Prevent duplicate membership at this institution or active membership elsewhere.
        existing = self._repo.get_membership(inv.institution_id, accepting_user_id)
        if existing:
            raise InstitutionError(
                "You already have a membership at this institution.", status_code=409
            )
        active_other = self._repo.get_active_membership_for_user(accepting_user_id)
        if active_other is not None:
            raise InstitutionError(
                "You already belong to another active research institution.",
                status_code=409,
            )

        inv.status = "ACCEPTED"
        inv.accepted_at = now
        inv.accepted_by_user_id = accepting_user_id
        self._repo.save_invitation(inv)

        membership = InstitutionMembership(
            id=generate_uuid(),
            institution_id=inv.institution_id,
            user_id=accepting_user_id,
            role=inv.role,
            status=InstitutionMembershipStatus.ACTIVE.value,
            invited_by_user_id=inv.invited_by_user_id,
        )
        self._repo.add_membership(membership)
        return membership

    def list_staff(
        self, institution_id: str, *, active_only: bool = True
    ) -> list[InstitutionMembership]:
        return self._repo.list_memberships(institution_id, active_only=active_only)

    def update_staff_role(
        self,
        institution: Institution,
        *,
        membership_id: str,
        new_role: str,
        actor_user_id: str,
    ) -> InstitutionMembership:
        _ensure_verified(institution)
        membership = self._db.get(InstitutionMembership, membership_id)
        if not membership or membership.institution_id != institution.id:
            raise InstitutionError("Staff member not found.", status_code=404)
        membership.role = new_role
        self._repo.save_membership(membership)
        return membership

    def revoke_staff(
        self,
        institution: Institution,
        *,
        membership_id: str,
        revoker_user_id: str,
        note: str | None = None,
    ) -> InstitutionMembership:
        membership = self._db.get(InstitutionMembership, membership_id)
        if not membership or membership.institution_id != institution.id:
            raise InstitutionError("Staff member not found.", status_code=404)
        if membership.status == InstitutionMembershipStatus.REVOKED.value:
            raise InstitutionError("Membership is already revoked.", status_code=409)
        membership.status = InstitutionMembershipStatus.REVOKED.value
        membership.revoked_by_user_id = revoker_user_id
        membership.revoked_at = utc_now()
        membership.revocation_note = note
        self._repo.save_membership(membership)
        self._audit.record(
            action="institution.staff.revoked",
            resource_type="institution_membership",
            resource_id=membership.id,
            actor_id=revoker_user_id,
            actor_role="institution_admin",
            outcome=AuditOutcome.SUCCESS,
        )
        return membership

    # ------------------------------------------------------------------
    # Site management
    # ------------------------------------------------------------------

    def create_site(
        self,
        institution: Institution,
        *,
        actor_user_id: str,
        site_name: str,
        trial_location_id: str | None = None,
        trial_id: str | None = None,
        department: str | None = None,
        contact_name: str | None = None,
        contact_email: str | None = None,
        contact_phone: str | None = None,
        contact_notes: str | None = None,
    ) -> InstitutionSite:
        _ensure_verified(institution)
        site = InstitutionSite(
            id=generate_uuid(),
            institution_id=institution.id,
            trial_location_id=trial_location_id,
            trial_id=trial_id,
            site_name=site_name.strip(),
            department=department,
            contact_name=contact_name,
            contact_email=contact_email,
            contact_phone=contact_phone,
            contact_notes=contact_notes,
            availability_status=SiteAvailabilityStatus.UNVERIFIED.value,
            availability_stale=True,
        )
        self._repo.create_site(site)
        return site

    def update_site(
        self,
        site: InstitutionSite,
        institution: Institution,
        *,
        actor_user_id: str,
        **kwargs: object,
    ) -> InstitutionSite:
        _ensure_site_belongs_to(site, institution)
        _ensure_verified(institution)
        allowed = {
            "site_name", "department", "contact_name", "contact_email",
            "contact_phone", "contact_notes", "trial_location_id", "trial_id",
        }
        for field, value in kwargs.items():
            if field in allowed:
                setattr(site, field, value)
        self._repo.save_site(site)
        return site

    def update_site_availability(
        self,
        site: InstitutionSite,
        institution: Institution,
        *,
        actor_user_id: str,
        new_status: str,
        verification_source: str | None = None,
        explanation: str | None = None,
    ) -> InstitutionSite:
        """Update site availability. Only authorised staff may call this."""
        _ensure_site_belongs_to(site, institution)
        _ensure_verified(institution)

        previous = site.availability_status
        site.availability_status = new_status
        site.availability_last_confirmed_at = utc_now()
        site.availability_last_confirmed_by_user_id = actor_user_id
        # Mark as fresh — the site-stale check will re-evaluate after SITE_STALE_DAYS.
        site.availability_stale = False
        self._repo.save_site(site)

        entry = SiteAvailabilityHistory(
            id=generate_uuid(),
            site_id=site.id,
            previous_status=previous,
            new_status=new_status,
            updated_by_user_id=actor_user_id,
            institution_id=institution.id,
            verification_source=verification_source,
            explanation=explanation,
        )
        self._repo.add_availability_history(entry)

        self._audit.record(
            action="site.availability.updated",
            resource_type="institution_site",
            resource_id=site.id,
            actor_id=actor_user_id,
            actor_role="institution_staff",
            outcome=AuditOutcome.SUCCESS,
        )
        return site

    def get_site(self, site_id: str, institution: Institution) -> InstitutionSite:
        site = self._repo.get_site(site_id)
        if not site:
            raise InstitutionError("Site not found.", status_code=404)
        _ensure_site_belongs_to(site, institution)
        return site

    def list_sites(self, institution: Institution) -> list[InstitutionSite]:
        return self._repo.list_sites(institution.id)

    def list_site_availability_history(
        self, site: InstitutionSite, institution: Institution
    ) -> list[SiteAvailabilityHistory]:
        _ensure_site_belongs_to(site, institution)
        return self._repo.list_availability_history(site.id)

    # ------------------------------------------------------------------
    # Enquiry management
    # ------------------------------------------------------------------

    def create_enquiry(
        self,
        *,
        patient_user_id: str,
        patient_profile_id: str,
        institution_id: str,
        site_id: str,
        trial_id: str | None,
        preferred_contact_method: str,
        patient_message: str | None,
        consent_given: bool,
        consent_scope: str | None,
        consent_purpose: str | None,
    ) -> PatientEnquiry:
        inst = self._repo.get_by_id(institution_id)
        if not inst or inst.verification_status != InstitutionVerificationStatus.VERIFIED.value:
            raise InstitutionError(
                "Cannot submit an enquiry to an unverified institution.", status_code=422
            )
        site = self._repo.get_site(site_id)
        if not site or site.institution_id != institution_id:
            raise InstitutionError("Site not found at this institution.", status_code=404)

        if not consent_given:
            raise InstitutionError(
                "Explicit consent is required to submit an enquiry.", status_code=422
            )

        profile = self._db.get(PatientProfile, patient_profile_id)
        if profile is None or profile.owner_user_id != patient_user_id:
            raise InstitutionError("Patient profile not found.", status_code=404)

        now = utc_now()
        enquiry = PatientEnquiry(
            id=generate_uuid(),
            patient_profile_id=patient_profile_id,
            patient_user_id=patient_user_id,
            institution_id=institution_id,
            site_id=site_id,
            trial_id=trial_id,
            status=EnquiryStatus.SUBMITTED.value,
            preferred_contact_method=preferred_contact_method,
            patient_message=patient_message,
            consent_given=consent_given,
            consent_timestamp=now,
            consent_scope=consent_scope,
            consent_purpose=consent_purpose,
            submitted_at=now,
        )
        self._repo.create_enquiry(enquiry)

        self._add_status_history(
            enquiry,
            previous=None,
            new=EnquiryStatus.SUBMITTED.value,
            changed_by=patient_user_id,
        )
        self._audit.record(
            action="enquiry.submitted",
            resource_type="patient_enquiry",
            resource_id=enquiry.id,
            actor_id=patient_user_id,
            actor_role="patient",
            outcome=AuditOutcome.SUCCESS,
        )
        return enquiry

    def get_enquiry_for_patient(
        self, enquiry_id: str, patient_user_id: str
    ) -> PatientEnquiry:
        enquiry = self._repo.get_enquiry(enquiry_id)
        if not enquiry or enquiry.patient_user_id != patient_user_id:
            raise InstitutionError("Enquiry not found.", status_code=404)
        return enquiry

    def get_enquiry_for_institution(
        self, enquiry_id: str, institution_id: str
    ) -> PatientEnquiry:
        enquiry = self._repo.get_enquiry(enquiry_id)
        if not enquiry or enquiry.institution_id != institution_id:
            raise InstitutionError("Enquiry not found.", status_code=404)
        return enquiry

    def list_patient_enquiries(
        self,
        patient_user_id: str,
        *,
        status: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[PatientEnquiry], int]:
        return self._repo.list_enquiries_for_patient(
            patient_user_id, status=status, offset=offset, limit=limit
        )

    def list_institution_enquiries(
        self,
        institution_id: str,
        *,
        site_id: str | None = None,
        trial_id: str | None = None,
        status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[PatientEnquiry], int]:
        return self._repo.list_enquiries_for_institution(
            institution_id,
            site_id=site_id,
            trial_id=trial_id,
            status=status,
            offset=offset,
            limit=limit,
        )

    def withdraw_enquiry(
        self, enquiry: PatientEnquiry, *, patient_user_id: str
    ) -> PatientEnquiry:
        if enquiry.patient_user_id != patient_user_id:
            raise InstitutionError("Not authorized.", status_code=403)
        _withdrawable_statuses = {
            EnquiryStatus.SUBMITTED.value,
            EnquiryStatus.RECEIVED_BY_CENTRE.value,
            EnquiryStatus.UNDER_REVIEW.value,
        }
        if enquiry.status not in _withdrawable_statuses:
            raise InstitutionError(
                f"Enquiry cannot be withdrawn in status '{enquiry.status}'.",
                status_code=409,
            )
        previous = enquiry.status
        enquiry.status = EnquiryStatus.PATIENT_WITHDREW.value
        enquiry.withdrawn_at = utc_now()
        self._repo.save_enquiry(enquiry)
        self._add_status_history(
            enquiry,
            previous=previous,
            new=EnquiryStatus.PATIENT_WITHDREW.value,
            changed_by=patient_user_id,
        )
        self._audit.record(
            action="enquiry.withdrawn",
            resource_type="patient_enquiry",
            resource_id=enquiry.id,
            actor_id=patient_user_id,
            actor_role="patient",
            outcome=AuditOutcome.SUCCESS,
        )
        return enquiry

    def update_enquiry_status(
        self,
        enquiry: PatientEnquiry,
        institution: Institution,
        *,
        actor_user_id: str,
        new_status: str,
        note: str | None = None,
    ) -> PatientEnquiry:
        _ensure_verified(institution)
        if enquiry.institution_id != institution.id:
            raise InstitutionError("Not authorized.", status_code=403)
        previous = enquiry.status
        enquiry.status = new_status
        if new_status == EnquiryStatus.RECEIVED_BY_CENTRE.value and not enquiry.received_at:
            enquiry.received_at = utc_now()
        if new_status in (EnquiryStatus.CLOSED.value, EnquiryStatus.REJECTED.value):
            enquiry.closed_at = utc_now()
        self._repo.save_enquiry(enquiry)
        self._add_status_history(
            enquiry, previous=previous, new=new_status,
            changed_by=actor_user_id, note=note,
        )
        return enquiry

    def respond_to_enquiry(
        self,
        enquiry: PatientEnquiry,
        institution: Institution,
        *,
        actor_user_id: str,
        message_body: str,
        visible_to_patient: bool = True,
    ) -> EnquiryMessage:
        _ensure_verified(institution)
        if enquiry.institution_id != institution.id:
            raise InstitutionError("Not authorized.", status_code=403)
        # Automatically advance status.
        if enquiry.status in (
            EnquiryStatus.RECEIVED_BY_CENTRE.value,
            EnquiryStatus.UNDER_REVIEW.value,
        ):
            self.update_enquiry_status(
                enquiry,
                institution,
                actor_user_id=actor_user_id,
                new_status=EnquiryStatus.RESPONSE_SENT.value,
            )
        msg = EnquiryMessage(
            id=generate_uuid(),
            enquiry_id=enquiry.id,
            sender_user_id=actor_user_id,
            sender_type="STAFF",
            body=message_body.strip(),
            visible_to_patient=visible_to_patient,
        )
        self._repo.add_enquiry_message(msg)
        self._audit.record(
            action="enquiry.response.sent",
            resource_type="patient_enquiry",
            resource_id=enquiry.id,
            actor_id=actor_user_id,
            actor_role="institution_staff",
            outcome=AuditOutcome.SUCCESS,
        )
        return msg

    def get_enquiry_messages(
        self,
        enquiry: PatientEnquiry,
        *,
        requesting_user_id: str,
        is_patient: bool,
    ) -> list[EnquiryMessage]:
        # Patients only see messages flagged visible_to_patient.
        if is_patient and enquiry.patient_user_id != requesting_user_id:
            raise InstitutionError("Not authorized.", status_code=403)
        return self._repo.list_enquiry_messages(
            enquiry.id, visible_to_patient_only=is_patient
        )

    def get_enquiry_status_history(self, enquiry_id: str) -> list[EnquiryStatusHistory]:
        return self._repo.list_enquiry_status_history(enquiry_id)

    # ------------------------------------------------------------------
    # Access helpers (used by API layer)
    # ------------------------------------------------------------------

    def get_active_membership(self, user_id: str) -> InstitutionMembership | None:
        return self._repo.get_active_membership_for_user(user_id)

    def require_active_membership(
        self, user_id: str
    ) -> tuple[InstitutionMembership, Institution]:
        mem = self.get_active_membership(user_id)
        if not mem:
            raise InstitutionError(
                "You are not a member of any research institution.", status_code=403
            )
        inst = self._repo.get_by_id(mem.institution_id)
        if not inst:
            raise InstitutionError("Institution not found.", status_code=404)
        return mem, inst

    def require_institution_admin(self, user_id: str) -> tuple[InstitutionMembership, Institution]:
        mem, inst = self.require_active_membership(user_id)
        if mem.role not in (
            InstitutionStaffRole.INSTITUTION_ADMIN.value,
        ):
            raise InstitutionError(
                "Only institution administrators may perform this action.", status_code=403
            )
        return mem, inst

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _add_status_history(
        self,
        enquiry: PatientEnquiry,
        *,
        previous: str | None,
        new: str,
        changed_by: str,
        note: str | None = None,
    ) -> None:
        entry = EnquiryStatusHistory(
            id=generate_uuid(),
            enquiry_id=enquiry.id,
            previous_status=previous,
            new_status=new,
            changed_by_user_id=changed_by,
            note=note,
        )
        self._repo.add_enquiry_status_history(entry)


# ---------------------------------------------------------------------------
# Module-level guard helpers
# ---------------------------------------------------------------------------

def _ensure_verified(institution: Institution) -> None:
    if institution.verification_status != InstitutionVerificationStatus.VERIFIED.value:
        raise InstitutionError(
            "This institution is not verified. Research features are only available "
            "to verified institutions.",
            status_code=403,
        )


def _ensure_modifiable(institution: Institution) -> None:
    if institution.verification_status == InstitutionVerificationStatus.SUSPENDED.value:
        raise InstitutionError(
            "This institution is suspended and cannot be modified.", status_code=403
        )


def _ensure_site_belongs_to(site: InstitutionSite, institution: Institution) -> None:
    if site.institution_id != institution.id:
        raise InstitutionError(
            "This site does not belong to your institution.", status_code=403
        )


def _record_verification_change(
    *,
    institution: Institution,
    new_status: InstitutionVerificationStatus,
    changed_by: str,
    note: str | None,
    repo: InstitutionRepository,
) -> None:
    previous = institution.verification_status
    institution.verification_status = new_status.value
    institution.verified_by_user_id = changed_by
    institution.verified_at = utc_now()
    institution.verification_note = note
    repo.save(institution)

    entry = InstitutionVerificationHistory(
        id=generate_uuid(),
        institution_id=institution.id,
        previous_status=previous,
        new_status=new_status.value,
        changed_by_user_id=changed_by,
        note=note,
    )
    repo.add_verification_history(entry)
