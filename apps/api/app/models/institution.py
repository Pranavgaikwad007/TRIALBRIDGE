"""Phase 13: Institution, staff, site, and enquiry ORM models.

Design principles:
- Institutions must be explicitly verified by an ADMIN before accessing research features.
- Staff are linked to a user_account and may only access their own institution's data.
- Enquiry records are append-only for status transitions (enquiry_status_history).
- Patient contact information is NEVER stored on the enquiry row; only the profile ID.
- All sensitive access produces AuditEvent records via AuditService.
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
    EnquiryContactMethod,
    EnquiryStatus,
    InstitutionMembershipStatus,
    InstitutionStaffRole,
    InstitutionType,
    InstitutionVerificationStatus,
    SiteAvailabilityStatus,
)


class Institution(Base, TimestampMixin):
    """A registered research institution awaiting or having received verification.

    Registration is always PENDING_VERIFICATION; only an ADMIN may transition
    the status to VERIFIED, REJECTED, or SUSPENDED.
    Suspended or rejected institutions cannot access research-centre features.
    """

    __tablename__ = "institutions"
    __table_args__ = (
        Index("ix_institutions_verification_status", "verification_status"),
        Index("ix_institutions_owner_user_id", "owner_user_id"),
        Index("ix_institutions_type", "institution_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    # The user account that submitted the registration.
    owner_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="RESTRICT"), nullable=False
    )

    name: Mapped[str] = mapped_column(String(512), nullable=False)
    institution_type: Mapped[str] = mapped_column(
        String(60), default=InstitutionType.HOSPITAL.value, nullable=False
    )

    # Official address
    address_line1: Mapped[str | None] = mapped_column(String(512), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(String(512), nullable=True)
    city: Mapped[str] = mapped_column(String(160), nullable=False)
    state: Mapped[str | None] = mapped_column(String(160), nullable=True)
    country: Mapped[str] = mapped_column(String(160), nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Contact information
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(80), nullable=True)

    # Accreditation / registration (self-reported by the institution)
    registration_number: Mapped[str | None] = mapped_column(String(200), nullable=True)
    accreditation_body: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # JSON list of document references (file name + description; no raw file content).
    verification_documents: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )

    verification_status: Mapped[str] = mapped_column(
        String(40),
        default=InstitutionVerificationStatus.PENDING_VERIFICATION.value,
        nullable=False,
    )
    # Set by the admin who performed the last verification action.
    verified_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    verification_history: Mapped[list[InstitutionVerificationHistory]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
        order_by="InstitutionVerificationHistory.created_at.desc()",
    )
    memberships: Mapped[list[InstitutionMembership]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
    )
    invitations: Mapped[list[InstitutionInvitation]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
    )
    sites: Mapped[list[InstitutionSite]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
    )
    enquiries: Mapped[list[PatientEnquiry]] = relationship(
        back_populates="institution",
        cascade="all, delete-orphan",
    )


class InstitutionVerificationHistory(Base, TimestampMixin):
    """Append-only history of verification status changes on an institution.

    Preserves who changed the status, when, and why — required for audit.
    """

    __tablename__ = "institution_verification_history"
    __table_args__ = (
        Index("ix_inst_verification_hist_institution_id", "institution_id"),
        Index("ix_inst_verification_hist_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    institution: Mapped[Institution] = relationship(back_populates="verification_history")


class InstitutionMembership(Base, TimestampMixin):
    """An active or historical staff membership at an institution.

    A staff member may only be active at one institution at a time for a given
    user account (enforced by the unique constraint). Cross-institution access
    is prevented at the application layer by checking this table.
    """

    __tablename__ = "institution_memberships"
    __table_args__ = (
        UniqueConstraint(
            "institution_id", "user_id", name="uq_institution_membership_user"
        ),
        Index("ix_institution_memberships_user_id", "user_id"),
        Index("ix_institution_memberships_status", "status"),
        Index("ix_institution_memberships_role", "role"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(
        String(60), default=InstitutionStaffRole.SITE_STAFF.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(40), default=InstitutionMembershipStatus.ACTIVE.value, nullable=False
    )
    invited_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    revoked_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    institution: Mapped[Institution] = relationship(back_populates="memberships")


class InstitutionInvitation(Base, TimestampMixin):
    """A pending invitation for a new staff member to join an institution.

    Invitations are single-use tokens. The token hash is stored (never the raw
    token). Accepting an invitation creates an InstitutionMembership row.
    """

    __tablename__ = "institution_invitations"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_institution_invitation_token"),
        Index("ix_institution_invitations_institution_id", "institution_id"),
        Index("ix_institution_invitations_invited_email", "invited_email"),
        Index("ix_institution_invitations_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False
    )
    invited_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    invited_email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(
        String(60), default=InstitutionStaffRole.SITE_STAFF.value, nullable=False
    )
    # SHA-256 of the raw invitation token (never stored in plain text).
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # INVITED | ACCEPTED | EXPIRED | REVOKED
    status: Mapped[str] = mapped_column(String(20), default="INVITED", nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    institution: Mapped[Institution] = relationship(back_populates="invitations")


class InstitutionSite(Base, TimestampMixin):
    """An institution-managed research site profile.

    An InstitutionSite optionally links to a TrialLocation (the registry-sourced
    site record). Linking allows the institution to manage site-level availability
    for a specific trial while the registry-sourced data remains unmodified.

    Site availability is NEVER inferred from registry data. UNVERIFIED is the
    default; only authorised staff may change it.
    """

    __tablename__ = "institution_sites"
    __table_args__ = (
        Index("ix_institution_sites_institution_id", "institution_id"),
        Index("ix_institution_sites_trial_location_id", "trial_location_id"),
        Index("ix_institution_sites_availability_status", "availability_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False
    )
    # Optional link to the registry-sourced trial location.
    trial_location_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trial_locations.id", ondelete="SET NULL"), nullable=True
    )
    # Denormalized trial FK for fast queries (set when trial_location_id is known).
    trial_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="SET NULL"), nullable=True
    )

    site_name: Mapped[str] = mapped_column(String(512), nullable=False)
    department: Mapped[str | None] = mapped_column(String(256), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    contact_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Institution-managed availability — NEVER auto-derived from registry status.
    availability_status: Mapped[str] = mapped_column(
        String(40),
        default=SiteAvailabilityStatus.UNVERIFIED.value,
        nullable=False,
    )
    availability_last_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    availability_last_confirmed_by_user_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True
    )
    # Mark as requiring revalidation after a configured period.
    availability_stale: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    availability_history: Mapped[list[SiteAvailabilityHistory]] = relationship(
        back_populates="site",
        cascade="all, delete-orphan",
        order_by="SiteAvailabilityHistory.created_at.desc()",
    )
    enquiries: Mapped[list[PatientEnquiry]] = relationship(
        back_populates="site",
        cascade="all, delete-orphan",
    )

    institution: Mapped[Institution] = relationship(back_populates="sites")


class SiteAvailabilityHistory(Base, TimestampMixin):
    """Append-only audit of site availability status changes.

    Preserves the full provenance of every availability update:
    who changed it, what it was before, what it became, and any explanation.
    """

    __tablename__ = "site_availability_history"
    __table_args__ = (
        Index("ix_site_availability_history_site_id", "site_id"),
        Index("ix_site_availability_history_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    site_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institution_sites.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    updated_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    # Recorded institution + site at time of update for audit resilience.
    institution_id: Mapped[str] = mapped_column(String(36), nullable=False)
    verification_source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    site: Mapped[InstitutionSite] = relationship(back_populates="availability_history")


class PatientEnquiry(Base, TimestampMixin):
    """A patient-to-research-centre enquiry.

    An enquiry is ONLY a request for contact. It does NOT imply eligibility,
    acceptance, guaranteed trial slot, or enrolment.

    Patient contact information is NEVER duplicated here: only the profile ID is
    stored. The minimum information necessary for the enquiry is what may be
    shared with the research centre.

    The patient must provide explicit consent before the enquiry is submitted.
    Consent purpose, timestamp, and scope are recorded with the enquiry.
    """

    __tablename__ = "patient_enquiries"
    __table_args__ = (
        Index("ix_patient_enquiries_patient_profile_id", "patient_profile_id"),
        Index("ix_patient_enquiries_institution_id", "institution_id"),
        Index("ix_patient_enquiries_site_id", "site_id"),
        Index("ix_patient_enquiries_trial_id", "trial_id"),
        Index("ix_patient_enquiries_status", "status"),
        Index("ix_patient_enquiries_submitted_at", "submitted_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    # The user account that owns this enquiry (denormalized from patient_profile).
    patient_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False
    )
    site_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institution_sites.id", ondelete="RESTRICT"), nullable=False
    )
    # Denormalized trial reference for filtering.
    trial_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="SET NULL"), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(40), default=EnquiryStatus.DRAFT.value, nullable=False
    )
    preferred_contact_method: Mapped[str] = mapped_column(
        String(20), default=EnquiryContactMethod.IN_APP.value, nullable=False
    )
    # Optional patient-supplied message (not medical records).
    patient_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Explicit consent fields — recorded at submission time.
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # What data the patient explicitly consented to share (e.g. "name, contact email").
    consent_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    consent_purpose: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Submission timestamp (None while in DRAFT).
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Set when the centre acknowledges receipt.
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Set when the enquiry is closed or resolved.
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Set when the patient withdraws the enquiry.
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    messages: Mapped[list[EnquiryMessage]] = relationship(
        back_populates="enquiry",
        cascade="all, delete-orphan",
        order_by="EnquiryMessage.sent_at",
    )
    status_history: Mapped[list[EnquiryStatusHistory]] = relationship(
        back_populates="enquiry",
        cascade="all, delete-orphan",
        order_by="EnquiryStatusHistory.created_at",
    )

    institution: Mapped[Institution] = relationship(back_populates="enquiries")
    site: Mapped[InstitutionSite] = relationship(back_populates="enquiries")


class EnquiryMessage(Base):
    """A message sent within a patient enquiry workflow.

    Messages from staff MUST NOT include full patient medical records.
    Messages are immutable after creation (append-only).
    """

    __tablename__ = "enquiry_messages"
    __table_args__ = (
        Index("ix_enquiry_messages_enquiry_id", "enquiry_id"),
        Index("ix_enquiry_messages_sent_at", "sent_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    enquiry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_enquiries.id", ondelete="CASCADE"), nullable=False
    )
    # Either the patient_user_id or a staff member's user_id.
    sender_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    # "PATIENT" or "STAFF" — avoids querying user accounts for display.
    sender_type: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    # Whether this message is visible to the patient.
    visible_to_patient: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    enquiry: Mapped[PatientEnquiry] = relationship(back_populates="messages")


class EnquiryStatusHistory(Base, TimestampMixin):
    """Append-only record of enquiry status transitions."""

    __tablename__ = "enquiry_status_history"
    __table_args__ = (
        Index("ix_enquiry_status_history_enquiry_id", "enquiry_id"),
        Index("ix_enquiry_status_history_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    enquiry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_enquiries.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    changed_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    enquiry: Mapped[PatientEnquiry] = relationship(back_populates="status_history")


__all__ = [
    "EnquiryMessage",
    "EnquiryStatusHistory",
    "Institution",
    "InstitutionInvitation",
    "InstitutionMembership",
    "InstitutionSite",
    "InstitutionVerificationHistory",
    "PatientEnquiry",
    "SiteAvailabilityHistory",
]
