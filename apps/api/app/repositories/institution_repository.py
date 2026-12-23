"""Data access layer for Phase 13 institution, site, and enquiry models."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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


class InstitutionRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Institutions
    # ------------------------------------------------------------------

    def create(self, institution: Institution) -> Institution:
        self._db.add(institution)
        self._db.flush()
        return institution

    def get_by_id(self, institution_id: str) -> Institution | None:
        return self._db.get(Institution, institution_id)

    def get_by_owner(self, owner_user_id: str) -> Institution | None:
        return self._db.scalars(
            select(Institution).where(Institution.owner_user_id == owner_user_id).limit(1)
        ).first()

    def list_all(
        self,
        *,
        verification_status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Institution], int]:
        q = select(Institution)
        if verification_status:
            q = q.where(Institution.verification_status == verification_status)
        total = self._db.scalar(select(func.count()).select_from(q.subquery())) or 0
        rows = list(self._db.scalars(q.offset(offset).limit(limit)))
        return rows, total

    def save(self, institution: Institution) -> Institution:
        self._db.flush()
        return institution

    # ------------------------------------------------------------------
    # Verification history
    # ------------------------------------------------------------------

    def add_verification_history(self, entry: InstitutionVerificationHistory) -> None:
        self._db.add(entry)
        self._db.flush()

    def get_verification_history(
        self, institution_id: str, *, limit: int = 50
    ) -> list[InstitutionVerificationHistory]:
        return list(
            self._db.scalars(
                select(InstitutionVerificationHistory)
                .where(InstitutionVerificationHistory.institution_id == institution_id)
                .order_by(InstitutionVerificationHistory.created_at.desc())
                .limit(limit)
            )
        )

    # ------------------------------------------------------------------
    # Memberships
    # ------------------------------------------------------------------

    def get_membership(self, institution_id: str, user_id: str) -> InstitutionMembership | None:
        return self._db.scalars(
            select(InstitutionMembership).where(
                InstitutionMembership.institution_id == institution_id,
                InstitutionMembership.user_id == user_id,
            )
        ).first()

    def get_active_membership_for_user(self, user_id: str) -> InstitutionMembership | None:
        """Return the user's first active membership (users are single-institution)."""
        return self._db.scalars(
            select(InstitutionMembership).where(
                InstitutionMembership.user_id == user_id,
                InstitutionMembership.status == "ACTIVE",
            )
        ).first()

    def list_memberships(
        self, institution_id: str, *, active_only: bool = True
    ) -> list[InstitutionMembership]:
        q = select(InstitutionMembership).where(
            InstitutionMembership.institution_id == institution_id
        )
        if active_only:
            q = q.where(InstitutionMembership.status == "ACTIVE")
        return list(self._db.scalars(q))

    def add_membership(self, membership: InstitutionMembership) -> InstitutionMembership:
        self._db.add(membership)
        self._db.flush()
        return membership

    def save_membership(self, membership: InstitutionMembership) -> InstitutionMembership:
        self._db.flush()
        return membership

    # ------------------------------------------------------------------
    # Invitations
    # ------------------------------------------------------------------

    def get_invitation_by_token_hash(self, token_hash: str) -> InstitutionInvitation | None:
        return self._db.scalars(
            select(InstitutionInvitation).where(
                InstitutionInvitation.token_hash == token_hash
            )
        ).first()

    def add_invitation(self, invitation: InstitutionInvitation) -> InstitutionInvitation:
        self._db.add(invitation)
        self._db.flush()
        return invitation

    def list_invitations(self, institution_id: str) -> list[InstitutionInvitation]:
        return list(
            self._db.scalars(
                select(InstitutionInvitation)
                .where(InstitutionInvitation.institution_id == institution_id)
                .order_by(InstitutionInvitation.created_at.desc())
            )
        )

    def save_invitation(self, invitation: InstitutionInvitation) -> InstitutionInvitation:
        self._db.flush()
        return invitation

    # ------------------------------------------------------------------
    # Institution sites
    # ------------------------------------------------------------------

    def create_site(self, site: InstitutionSite) -> InstitutionSite:
        self._db.add(site)
        self._db.flush()
        return site

    def get_site(self, site_id: str) -> InstitutionSite | None:
        return self._db.get(InstitutionSite, site_id)

    def list_sites(
        self, institution_id: str, *, active_only: bool = True
    ) -> list[InstitutionSite]:
        q = select(InstitutionSite).where(
            InstitutionSite.institution_id == institution_id
        )
        if active_only:
            q = q.where(InstitutionSite.is_active.is_(True))
        return list(self._db.scalars(q.order_by(InstitutionSite.site_name)))

    def save_site(self, site: InstitutionSite) -> InstitutionSite:
        self._db.flush()
        return site

    def add_availability_history(self, entry: SiteAvailabilityHistory) -> None:
        self._db.add(entry)
        self._db.flush()

    def list_availability_history(
        self, site_id: str, *, limit: int = 50
    ) -> list[SiteAvailabilityHistory]:
        return list(
            self._db.scalars(
                select(SiteAvailabilityHistory)
                .where(SiteAvailabilityHistory.site_id == site_id)
                .order_by(SiteAvailabilityHistory.created_at.desc())
                .limit(limit)
            )
        )

    # ------------------------------------------------------------------
    # Enquiries
    # ------------------------------------------------------------------

    def create_enquiry(self, enquiry: PatientEnquiry) -> PatientEnquiry:
        self._db.add(enquiry)
        self._db.flush()
        return enquiry

    def get_enquiry(self, enquiry_id: str) -> PatientEnquiry | None:
        return self._db.get(PatientEnquiry, enquiry_id)

    def list_enquiries_for_patient(
        self,
        patient_user_id: str,
        *,
        status: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[PatientEnquiry], int]:
        q = select(PatientEnquiry).where(
            PatientEnquiry.patient_user_id == patient_user_id
        )
        if status:
            q = q.where(PatientEnquiry.status == status)
        total = self._db.scalar(select(func.count()).select_from(q.subquery())) or 0
        rows = list(
            self._db.scalars(
                q.order_by(PatientEnquiry.submitted_at.desc()).offset(offset).limit(limit)
            )
        )
        return rows, total

    def list_enquiries_for_institution(
        self,
        institution_id: str,
        *,
        site_id: str | None = None,
        trial_id: str | None = None,
        status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[PatientEnquiry], int]:
        q = select(PatientEnquiry).where(
            PatientEnquiry.institution_id == institution_id
        )
        if site_id:
            q = q.where(PatientEnquiry.site_id == site_id)
        if trial_id:
            q = q.where(PatientEnquiry.trial_id == trial_id)
        if status:
            q = q.where(PatientEnquiry.status == status)
        total = self._db.scalar(select(func.count()).select_from(q.subquery())) or 0
        rows = list(
            self._db.scalars(
                q.order_by(PatientEnquiry.submitted_at.desc()).offset(offset).limit(limit)
            )
        )
        return rows, total

    def save_enquiry(self, enquiry: PatientEnquiry) -> PatientEnquiry:
        self._db.flush()
        return enquiry

    def add_enquiry_message(self, message: EnquiryMessage) -> EnquiryMessage:
        self._db.add(message)
        self._db.flush()
        return message

    def list_enquiry_messages(
        self, enquiry_id: str, *, visible_to_patient_only: bool = False
    ) -> list[EnquiryMessage]:
        q = select(EnquiryMessage).where(EnquiryMessage.enquiry_id == enquiry_id)
        if visible_to_patient_only:
            q = q.where(EnquiryMessage.visible_to_patient.is_(True))
        return list(self._db.scalars(q.order_by(EnquiryMessage.sent_at)))

    def add_enquiry_status_history(self, entry: EnquiryStatusHistory) -> None:
        self._db.add(entry)
        self._db.flush()

    def list_enquiry_status_history(
        self, enquiry_id: str
    ) -> list[EnquiryStatusHistory]:
        return list(
            self._db.scalars(
                select(EnquiryStatusHistory)
                .where(EnquiryStatusHistory.enquiry_id == enquiry_id)
                .order_by(EnquiryStatusHistory.created_at)
            )
        )
