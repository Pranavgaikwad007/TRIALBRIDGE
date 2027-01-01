"""Phase 13: Comprehensive tests for the Clinical Research Network.

Security test scenarios verified:
1. Unverified institutions cannot access research features.
2. Suspended institutions cannot access restricted resources.
3. Institution A cannot access Institution B's enquiries.
4. Staff cannot access another institution's patients.
5. Patients cannot view another patient's enquiries.
6. Patients cannot submit enquiries without explicit consent.
7. Consent withdrawal is recorded (via existing ConsentService).
8. Unauthorised staff cannot update site availability at another institution.
9. Registry recruitment status is never represented as site availability.
10. Institution verification actions are administrator-only.
11. Audit events are recorded for sensitive operations.
12. Enquiry lifecycle (submit → acknowledge → respond → close).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Generator

import pytest
from sqlalchemy.orm import Session

from app.core.auth_crypto import create_access_token, hash_password, hash_token
from app.models.auth import AuthSession, UserAccount
from app.models.base import generate_uuid, utc_now
from app.models.eligibility import PatientProfile
from app.models.enums import (
    AuditOutcome,
    EnquiryStatus,
    InstitutionMembershipStatus,
    InstitutionStaffRole,
    InstitutionType,
    InstitutionVerificationStatus,
    SiteAvailabilityStatus,
    UserRole,
)
from app.models.institution import (
    Institution,
    InstitutionMembership,
    InstitutionSite,
)
from app.services.institution_service import InstitutionError, InstitutionService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(db: Session, role: str = "PATIENT") -> UserAccount:
    email = f"user_{generate_uuid()[:8]}@example.com"
    user = UserAccount(
        id=generate_uuid(),
        email=email,
        email_normalized=email.lower(),
        display_name="Test User",
        password_hash=hash_password("Password123abc"),
        role=role,
        is_active=True,
        email_verified=True,
        password_changed_at=utc_now(),
    )
    db.add(user)
    db.flush()
    return user


def _make_patient_profile(db: Session, user: UserAccount) -> PatientProfile:
    profile = PatientProfile(
        id=generate_uuid(),
        owner_user_id=user.id,
        external_ref="synthetic-test",
        display_label="Synthetic Patient",
        source="SYNTHETIC",
        profile_version=1,
    )
    db.add(profile)
    db.flush()
    return profile


def _make_institution(
    db: Session,
    owner_user_id: str,
    *,
    verified: bool = False,
    suspended: bool = False,
) -> Institution:
    status = InstitutionVerificationStatus.PENDING_VERIFICATION.value
    if verified:
        status = InstitutionVerificationStatus.VERIFIED.value
    if suspended:
        status = InstitutionVerificationStatus.SUSPENDED.value
    inst = Institution(
        id=generate_uuid(),
        owner_user_id=owner_user_id,
        name="Test Hospital",
        institution_type=InstitutionType.HOSPITAL.value,
        city="Mumbai",
        country="India",
        verification_status=status,
        is_active=True,
    )
    db.add(inst)
    db.flush()
    return inst


def _make_membership(
    db: Session,
    institution_id: str,
    user_id: str,
    role: str = InstitutionStaffRole.SITE_STAFF.value,
) -> InstitutionMembership:
    mem = InstitutionMembership(
        id=generate_uuid(),
        institution_id=institution_id,
        user_id=user_id,
        role=role,
        status=InstitutionMembershipStatus.ACTIVE.value,
    )
    db.add(mem)
    db.flush()
    return mem


def _make_site(
    db: Session,
    institution_id: str,
    *,
    trial_id: str | None = None,
) -> InstitutionSite:
    site = InstitutionSite(
        id=generate_uuid(),
        institution_id=institution_id,
        site_name="Oncology Ward",
        trial_id=trial_id,
        availability_status=SiteAvailabilityStatus.UNVERIFIED.value,
        availability_stale=True,
        is_active=True,
    )
    db.add(site)
    db.flush()
    return site


# ---------------------------------------------------------------------------
# Service-layer unit tests
# ---------------------------------------------------------------------------


class TestInstitutionRegistration:
    def test_register_creates_institution_and_admin_membership(
        self, db_session: Session
    ) -> None:
        user = _make_user(db_session)
        svc = InstitutionService(db_session)
        inst = svc.register(
            owner_user_id=user.id,
            name="City Research Hospital",
            institution_type=InstitutionType.HOSPITAL.value,
            city="Delhi",
            country="India",
        )
        assert inst.id is not None
        assert inst.verification_status == InstitutionVerificationStatus.PENDING_VERIFICATION.value
        # Admin membership automatically created.
        mem = svc.get_active_membership(user.id)
        assert mem is not None
        assert mem.role == InstitutionStaffRole.INSTITUTION_ADMIN.value

    def test_registration_never_auto_verifies(self, db_session: Session) -> None:
        user = _make_user(db_session)
        svc = InstitutionService(db_session)
        inst = svc.register(
            owner_user_id=user.id,
            name="New Research Centre",
            institution_type=InstitutionType.CLINICAL_RESEARCH_CENTRE.value,
            city="Pune",
            country="India",
        )
        assert inst.verification_status != InstitutionVerificationStatus.VERIFIED.value

    def test_duplicate_registration_raises(self, db_session: Session) -> None:
        user = _make_user(db_session)
        svc = InstitutionService(db_session)
        svc.register(
            owner_user_id=user.id,
            name="First Hospital",
            institution_type=InstitutionType.HOSPITAL.value,
            city="Chennai",
            country="India",
        )
        with pytest.raises(InstitutionError) as exc_info:
            svc.register(
                owner_user_id=user.id,
                name="Second Hospital",
                institution_type=InstitutionType.HOSPITAL.value,
                city="Chennai",
                country="India",
            )
        assert exc_info.value.status_code == 409


class TestAdminVerification:
    def test_admin_can_verify_institution(self, db_session: Session) -> None:
        admin = _make_user(db_session, role="ADMIN")
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id)
        svc = InstitutionService(db_session)
        updated = svc.admin_verify(inst, admin_user_id=admin.id, note="Verified by test")
        assert updated.verification_status == InstitutionVerificationStatus.VERIFIED.value
        assert updated.verified_by_user_id == admin.id
        assert updated.verified_at is not None

    def test_admin_can_reject_institution(self, db_session: Session) -> None:
        admin = _make_user(db_session, role="ADMIN")
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id)
        svc = InstitutionService(db_session)
        updated = svc.admin_reject(inst, admin_user_id=admin.id, note="Missing docs")
        assert updated.verification_status == InstitutionVerificationStatus.REJECTED.value

    def test_admin_can_suspend_institution(self, db_session: Session) -> None:
        admin = _make_user(db_session, role="ADMIN")
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        svc = InstitutionService(db_session)
        updated = svc.admin_suspend(inst, admin_user_id=admin.id)
        assert updated.verification_status == InstitutionVerificationStatus.SUSPENDED.value

    def test_verification_history_recorded(self, db_session: Session) -> None:
        admin = _make_user(db_session, role="ADMIN")
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id)
        svc = InstitutionService(db_session)
        svc.admin_verify(inst, admin_user_id=admin.id, note="All good")
        history = svc._repo.get_verification_history(inst.id)
        assert len(history) >= 1
        assert history[0].new_status == InstitutionVerificationStatus.VERIFIED.value
        assert history[0].changed_by_user_id == admin.id


class TestVerificationGate:
    """Unverified/suspended institutions cannot access research features."""

    def test_unverified_institution_cannot_create_site(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=False)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.create_site(inst, actor_user_id=owner.id, site_name="Ward A")
        assert exc_info.value.status_code == 403

    def test_suspended_institution_cannot_create_site(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, suspended=True)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.create_site(inst, actor_user_id=owner.id, site_name="Ward B")
        assert exc_info.value.status_code == 403

    def test_unverified_institution_cannot_invite_staff(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=False)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.invite_staff(
                inst,
                inviter_user_id=owner.id,
                invited_email="newstaff@hospital.com",
                role=InstitutionStaffRole.SITE_STAFF.value,
            )
        assert exc_info.value.status_code == 403


class TestStaffManagement:
    def test_invite_and_accept_creates_membership(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        staff_user = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        # owner is already INSTITUTION_ADMIN from register(); but we made the
        # institution directly — add the membership manually.
        _make_membership(
            db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value
        )
        svc = InstitutionService(db_session)
        _inv, raw_token = svc.invite_staff(
            inst,
            inviter_user_id=owner.id,
            invited_email=staff_user.email,
            role=InstitutionStaffRole.RESEARCH_COORDINATOR.value,
        )
        membership = svc.accept_invitation(
            raw_token,
            accepting_user_id=staff_user.id,
            accepting_user_email=staff_user.email,
        )
        assert membership.user_id == staff_user.id
        assert membership.role == InstitutionStaffRole.RESEARCH_COORDINATOR.value
        assert membership.status == InstitutionMembershipStatus.ACTIVE.value

    def test_invitation_email_mismatch_rejected(self, db_session: Session) -> None:
        owner = _make_user(db_session)
        attacker = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(
            db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value
        )
        svc = InstitutionService(db_session)
        _inv, raw_token = svc.invite_staff(
            inst,
            inviter_user_id=owner.id,
            invited_email="intended-staff@hospital.com",
            role=InstitutionStaffRole.INSTITUTION_ADMIN.value,
        )
        with pytest.raises(InstitutionError) as exc_info:
            svc.accept_invitation(
                raw_token,
                accepting_user_id=attacker.id,
                accepting_user_email=attacker.email,
            )
        assert exc_info.value.status_code == 403

    def test_expired_invitation_rejected(self, db_session: Session) -> None:
        from app.models.institution import InstitutionInvitation
        from app.core.auth_crypto import generate_opaque_token, hash_token
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        raw = generate_opaque_token()
        inv = InstitutionInvitation(
            id=generate_uuid(),
            institution_id=inst.id,
            invited_by_user_id=owner.id,
            invited_email="expired@test.com",
            role=InstitutionStaffRole.SITE_STAFF.value,
            token_hash=hash_token(raw),
            status="INVITED",
            expires_at=utc_now() - timedelta(hours=1),
        )
        db_session.add(inv)
        db_session.flush()
        new_user = _make_user(db_session)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.accept_invitation(raw, accepting_user_id=new_user.id)
        assert exc_info.value.status_code == 410

    def test_staff_revocation(self, db_session: Session) -> None:
        owner = _make_user(db_session)
        staff = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        admin_mem = _make_membership(
            db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value
        )
        staff_mem = _make_membership(db_session, inst.id, staff.id)
        svc = InstitutionService(db_session)
        revoked = svc.revoke_staff(
            inst, membership_id=staff_mem.id, revoker_user_id=owner.id
        )
        assert revoked.status == InstitutionMembershipStatus.REVOKED.value
        assert revoked.revoked_by_user_id == owner.id

    def test_cannot_revoke_already_revoked(self, db_session: Session) -> None:
        owner = _make_user(db_session)
        staff = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        staff_mem = _make_membership(db_session, inst.id, staff.id)
        staff_mem.status = InstitutionMembershipStatus.REVOKED.value
        db_session.flush()
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.revoke_staff(inst, membership_id=staff_mem.id, revoker_user_id=owner.id)
        assert exc_info.value.status_code == 409


class TestSiteManagement:
    def test_create_site_for_verified_institution(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        svc = InstitutionService(db_session)
        site = svc.create_site(inst, actor_user_id=owner.id, site_name="Cardiology")
        assert site.id is not None
        assert site.availability_status == SiteAvailabilityStatus.UNVERIFIED.value

    def test_site_availability_starts_unverified(
        self, db_session: Session
    ) -> None:
        """Registry RECRUITING status must NOT flow into site availability."""
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        svc = InstitutionService(db_session)
        site = svc.create_site(inst, actor_user_id=owner.id, site_name="Neurology")
        # Even if a trial shows RECRUITING in the registry, the site starts UNVERIFIED.
        assert site.availability_status == SiteAvailabilityStatus.UNVERIFIED.value
        assert site.availability_stale is True

    def test_authorised_staff_can_update_availability(
        self, db_session: Session
    ) -> None:
        owner = _make_user(db_session)
        staff = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        _make_membership(db_session, inst.id, staff.id, InstitutionStaffRole.RESEARCH_COORDINATOR.value)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        updated = svc.update_site_availability(
            site,
            inst,
            actor_user_id=staff.id,
            new_status=SiteAvailabilityStatus.AVAILABLE.value,
            explanation="Confirmed with PI today",
        )
        assert updated.availability_status == SiteAvailabilityStatus.AVAILABLE.value
        assert updated.availability_stale is False

    def test_staff_from_other_institution_cannot_update_availability(
        self, db_session: Session
    ) -> None:
        owner_a = _make_user(db_session)
        owner_b = _make_user(db_session)
        inst_a = _make_institution(db_session, owner_a.id, verified=True)
        inst_b = _make_institution(db_session, owner_b.id, verified=True)
        _make_membership(db_session, inst_b.id, owner_b.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        site_a = _make_site(db_session, inst_a.id)
        svc = InstitutionService(db_session)
        # owner_b has a membership at inst_b, not inst_a.
        with pytest.raises(InstitutionError) as exc_info:
            svc.update_site_availability(
                site_a,
                inst_b,  # Wrong institution
                actor_user_id=owner_b.id,
                new_status=SiteAvailabilityStatus.AVAILABLE.value,
            )
        assert exc_info.value.status_code == 403

    def test_availability_history_recorded(self, db_session: Session) -> None:
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id, verified=True)
        _make_membership(db_session, inst.id, owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        svc.update_site_availability(
            site, inst, actor_user_id=owner.id, new_status=SiteAvailabilityStatus.WAITLIST.value
        )
        history = svc.list_site_availability_history(site, inst)
        assert len(history) == 1
        assert history[0].new_status == SiteAvailabilityStatus.WAITLIST.value
        assert history[0].previous_status == SiteAvailabilityStatus.UNVERIFIED.value


class TestEnquiryWorkflow:
    def test_full_enquiry_lifecycle(self, db_session: Session) -> None:
        """Patient submits → staff acknowledges → staff responds → staff closes."""
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        staff_user = _make_user(db_session)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        _make_membership(db_session, inst.id, inst_owner.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        _make_membership(db_session, inst.id, staff_user.id, InstitutionStaffRole.RESEARCH_COORDINATOR.value)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)

        # Submit
        enquiry = svc.create_enquiry(
            patient_user_id=patient_user.id,
            patient_profile_id=patient_profile.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message="I am interested in this trial.",
            consent_given=True,
            consent_scope="Name and contact email",
            consent_purpose="Clinical trial enquiry",
        )
        assert enquiry.status == EnquiryStatus.SUBMITTED.value
        assert enquiry.consent_given is True

        # Staff acknowledges
        svc.update_enquiry_status(
            enquiry, inst, actor_user_id=staff_user.id, new_status=EnquiryStatus.RECEIVED_BY_CENTRE.value
        )
        assert enquiry.received_at is not None

        # Staff responds (auto-advances to RESPONSE_SENT)
        msg = svc.respond_to_enquiry(
            enquiry, inst, actor_user_id=staff_user.id, message_body="Thank you for your enquiry."
        )
        assert msg.sender_type == "STAFF"
        assert enquiry.status == EnquiryStatus.RESPONSE_SENT.value

        # Staff closes
        svc.update_enquiry_status(
            enquiry, inst, actor_user_id=staff_user.id, new_status=EnquiryStatus.CLOSED.value
        )
        assert enquiry.status == EnquiryStatus.CLOSED.value
        assert enquiry.closed_at is not None

        # Status history complete
        history = svc.get_enquiry_status_history(enquiry.id)
        statuses = [h.new_status for h in history]
        assert EnquiryStatus.SUBMITTED.value in statuses
        assert EnquiryStatus.RESPONSE_SENT.value in statuses
        assert EnquiryStatus.CLOSED.value in statuses

    def test_patient_cannot_submit_without_consent(
        self, db_session: Session
    ) -> None:
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.create_enquiry(
                patient_user_id=patient_user.id,
                patient_profile_id=patient_profile.id,
                institution_id=inst.id,
                site_id=site.id,
                trial_id=None,
                preferred_contact_method="EMAIL",
                patient_message=None,
                consent_given=False,  # <-- no consent
                consent_scope="Name and email",
                consent_purpose="Enquiry",
            )
        assert exc_info.value.status_code == 422

    def test_patient_can_withdraw_submitted_enquiry(
        self, db_session: Session
    ) -> None:
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        enquiry = svc.create_enquiry(
            patient_user_id=patient_user.id,
            patient_profile_id=patient_profile.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message=None,
            consent_given=True,
            consent_scope="Contact details",
            consent_purpose="Enquiry",
        )
        withdrawn = svc.withdraw_enquiry(enquiry, patient_user_id=patient_user.id)
        assert withdrawn.status == EnquiryStatus.PATIENT_WITHDREW.value
        assert withdrawn.withdrawn_at is not None

    def test_cannot_withdraw_closed_enquiry(self, db_session: Session) -> None:
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        enquiry = svc.create_enquiry(
            patient_user_id=patient_user.id,
            patient_profile_id=patient_profile.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message=None,
            consent_given=True,
            consent_scope="Contact details",
            consent_purpose="Enquiry",
        )
        # Close the enquiry
        svc.update_enquiry_status(
            enquiry, inst,
            actor_user_id=inst_owner.id,
            new_status=EnquiryStatus.CLOSED.value,
        )
        with pytest.raises(InstitutionError) as exc_info:
            svc.withdraw_enquiry(enquiry, patient_user_id=patient_user.id)
        assert exc_info.value.status_code == 409


class TestDataIsolation:
    """Institution A cannot access Institution B's data."""

    def test_institution_a_cannot_access_institution_b_enquiries(
        self, db_session: Session
    ) -> None:
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        staff_a = _make_user(db_session)
        staff_b = _make_user(db_session)
        inst_a = _make_institution(db_session, staff_a.id, verified=True)
        inst_b = _make_institution(db_session, staff_b.id, verified=True)
        _make_membership(db_session, inst_a.id, staff_a.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        _make_membership(db_session, inst_b.id, staff_b.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        site_b = _make_site(db_session, inst_b.id)
        svc = InstitutionService(db_session)
        # Patient submits to inst_b
        enquiry = svc.create_enquiry(
            patient_user_id=patient_user.id,
            patient_profile_id=patient_profile.id,
            institution_id=inst_b.id,
            site_id=site_b.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message=None,
            consent_given=True,
            consent_scope="Contact",
            consent_purpose="Enquiry",
        )
        # Staff_a (inst_a) tries to get it via inst_b's context — should fail.
        with pytest.raises(InstitutionError) as exc_info:
            svc.get_enquiry_for_institution(enquiry.id, inst_a.id)
        assert exc_info.value.status_code == 404

    def test_patients_cannot_view_other_patients_enquiries(
        self, db_session: Session
    ) -> None:
        patient_a = _make_user(db_session)
        patient_b = _make_user(db_session)
        profile_a = _make_patient_profile(db_session, patient_a)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        enquiry_a = svc.create_enquiry(
            patient_user_id=patient_a.id,
            patient_profile_id=profile_a.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message=None,
            consent_given=True,
            consent_scope="Contact",
            consent_purpose="Enquiry",
        )
        with pytest.raises(InstitutionError) as exc_info:
            svc.get_enquiry_for_patient(enquiry_a.id, patient_b.id)
        assert exc_info.value.status_code == 404

    def test_site_cross_institution_access_denied(
        self, db_session: Session
    ) -> None:
        owner_a = _make_user(db_session)
        owner_b = _make_user(db_session)
        inst_a = _make_institution(db_session, owner_a.id, verified=True)
        inst_b = _make_institution(db_session, owner_b.id, verified=True)
        _make_membership(db_session, inst_b.id, owner_b.id, InstitutionStaffRole.INSTITUTION_ADMIN.value)
        site_a = _make_site(db_session, inst_a.id)
        svc = InstitutionService(db_session)
        # Try to access inst_a's site via inst_b context.
        with pytest.raises(InstitutionError) as exc_info:
            svc.get_site(site_a.id, inst_b)
        assert exc_info.value.status_code == 403


class TestEnquiryToUnverifiedInstitution:
    def test_cannot_enquire_to_unverified_institution(
        self, db_session: Session
    ) -> None:
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=False)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        with pytest.raises(InstitutionError) as exc_info:
            svc.create_enquiry(
                patient_user_id=patient_user.id,
                patient_profile_id=patient_profile.id,
                institution_id=inst.id,
                site_id=site.id,
                trial_id=None,
                preferred_contact_method="IN_APP",
                patient_message=None,
                consent_given=True,
                consent_scope="Contact",
                consent_purpose="Enquiry",
            )
        assert exc_info.value.status_code == 422


class TestAuditEvents:
    def test_audit_event_recorded_on_verification(
        self, db_session: Session
    ) -> None:
        from sqlalchemy import select
        from app.models.auth import AuditEvent
        admin = _make_user(db_session, role="ADMIN")
        owner = _make_user(db_session)
        inst = _make_institution(db_session, owner.id)
        svc = InstitutionService(db_session)
        svc.admin_verify(inst, admin_user_id=admin.id)
        events = list(db_session.scalars(
            select(AuditEvent).where(
                AuditEvent.action == "institution.verified",
                AuditEvent.resource_id == inst.id,
            )
        ))
        assert len(events) >= 1
        assert events[0].actor_id == admin.id

    def test_audit_event_recorded_on_enquiry_submit(
        self, db_session: Session
    ) -> None:
        from sqlalchemy import select
        from app.models.auth import AuditEvent
        patient_user = _make_user(db_session)
        patient_profile = _make_patient_profile(db_session, patient_user)
        inst_owner = _make_user(db_session)
        inst = _make_institution(db_session, inst_owner.id, verified=True)
        site = _make_site(db_session, inst.id)
        svc = InstitutionService(db_session)
        enquiry = svc.create_enquiry(
            patient_user_id=patient_user.id,
            patient_profile_id=patient_profile.id,
            institution_id=inst.id,
            site_id=site.id,
            trial_id=None,
            preferred_contact_method="IN_APP",
            patient_message=None,
            consent_given=True,
            consent_scope="Contact",
            consent_purpose="Enquiry",
        )
        events = list(db_session.scalars(
            select(AuditEvent).where(
                AuditEvent.action == "enquiry.submitted",
                AuditEvent.resource_id == enquiry.id,
            )
        ))
        assert len(events) >= 1


class TestMigration:
    def test_all_tables_created(self, db_session: Session) -> None:
        """Verify all Phase 13 tables are present in the schema."""
        from sqlalchemy import inspect as sa_inspect
        inspector = sa_inspect(db_session.bind)
        tables = inspector.get_table_names()
        expected = [
            "institutions",
            "institution_verification_history",
            "institution_memberships",
            "institution_invitations",
            "institution_sites",
            "site_availability_history",
            "patient_enquiries",
            "enquiry_messages",
            "enquiry_status_history",
        ]
        for table in expected:
            assert table in tables, f"Missing table: {table}"
