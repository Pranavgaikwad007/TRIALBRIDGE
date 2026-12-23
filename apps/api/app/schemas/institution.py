"""Phase 13: Pydantic schemas for institutions, sites, and enquiries."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Institution schemas
# ---------------------------------------------------------------------------

class InstitutionRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=512)
    institution_type: str = Field(..., description="InstitutionType enum value")
    city: str = Field(..., min_length=1, max_length=160)
    country: str = Field(..., min_length=1, max_length=160)
    state: str | None = Field(None, max_length=160)
    address_line1: str | None = Field(None, max_length=512)
    address_line2: str | None = Field(None, max_length=512)
    postal_code: str | None = Field(None, max_length=64)
    website: str | None = Field(None, max_length=512)
    contact_email: str | None = Field(None, max_length=320)
    contact_phone: str | None = Field(None, max_length=80)
    registration_number: str | None = Field(None, max_length=200)
    accreditation_body: str | None = Field(None, max_length=200)


class InstitutionUpdateRequest(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=512)
    website: str | None = Field(None, max_length=512)
    contact_email: str | None = Field(None, max_length=320)
    contact_phone: str | None = Field(None, max_length=80)
    address_line1: str | None = Field(None, max_length=512)
    address_line2: str | None = Field(None, max_length=512)
    state: str | None = Field(None, max_length=160)
    postal_code: str | None = Field(None, max_length=64)
    registration_number: str | None = Field(None, max_length=200)
    accreditation_body: str | None = Field(None, max_length=200)


class InstitutionVerificationActionRequest(BaseModel):
    note: str | None = Field(None, max_length=1000)


class InstitutionResponse(BaseModel):
    id: str
    owner_user_id: str
    name: str
    institution_type: str
    city: str
    state: str | None
    country: str
    postal_code: str | None
    address_line1: str | None
    address_line2: str | None
    website: str | None
    contact_email: str | None
    contact_phone: str | None
    registration_number: str | None
    accreditation_body: str | None
    verification_status: str
    verified_at: datetime | None
    verification_note: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InstitutionVerificationHistoryResponse(BaseModel):
    id: str
    institution_id: str
    previous_status: str | None
    new_status: str
    changed_by_user_id: str
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Staff / membership schemas
# ---------------------------------------------------------------------------

class StaffInviteRequest(BaseModel):
    invited_email: str = Field(..., max_length=320)
    role: str = Field(..., description="InstitutionStaffRole enum value")


class StaffRoleUpdateRequest(BaseModel):
    role: str = Field(..., description="InstitutionStaffRole enum value")


class MembershipResponse(BaseModel):
    id: str
    institution_id: str
    user_id: str
    role: str
    status: str
    invited_by_user_id: str | None
    revoked_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InvitationResponse(BaseModel):
    id: str
    institution_id: str
    invited_email: str
    role: str
    status: str
    expires_at: datetime
    accepted_at: datetime | None

    model_config = {"from_attributes": True}


class AcceptInvitationRequest(BaseModel):
    token: str = Field(..., min_length=10)


# ---------------------------------------------------------------------------
# Site schemas
# ---------------------------------------------------------------------------

class SiteCreateRequest(BaseModel):
    site_name: str = Field(..., min_length=2, max_length=512)
    trial_location_id: str | None = None
    trial_id: str | None = None
    department: str | None = Field(None, max_length=256)
    contact_name: str | None = Field(None, max_length=256)
    contact_email: str | None = Field(None, max_length=320)
    contact_phone: str | None = Field(None, max_length=80)
    contact_notes: str | None = None


class SiteUpdateRequest(BaseModel):
    site_name: str | None = Field(None, min_length=2, max_length=512)
    department: str | None = Field(None, max_length=256)
    contact_name: str | None = Field(None, max_length=256)
    contact_email: str | None = Field(None, max_length=320)
    contact_phone: str | None = Field(None, max_length=80)
    contact_notes: str | None = None
    trial_location_id: str | None = None
    trial_id: str | None = None


class SiteAvailabilityUpdateRequest(BaseModel):
    availability_status: str = Field(..., description="SiteAvailabilityStatus enum value")
    verification_source: str | None = Field(None, max_length=512)
    explanation: str | None = Field(None, max_length=2000)


class SiteResponse(BaseModel):
    id: str
    institution_id: str
    trial_location_id: str | None
    trial_id: str | None
    site_name: str
    department: str | None
    contact_name: str | None
    # Contact email/phone omitted from public-facing responses by default;
    # only included when the caller has institution access.
    availability_status: str
    availability_last_confirmed_at: datetime | None
    availability_stale: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SiteDetailResponse(SiteResponse):
    """Extended site response — only returned to institution staff."""

    contact_email: str | None
    contact_phone: str | None
    contact_notes: str | None


class SiteAvailabilityHistoryResponse(BaseModel):
    id: str
    site_id: str
    previous_status: str | None
    new_status: str
    updated_by_user_id: str
    institution_id: str
    verification_source: str | None
    explanation: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Enquiry schemas
# ---------------------------------------------------------------------------

ENQUIRY_DISCLAIMER = (
    "Submitting this enquiry does NOT mean you are eligible for the trial, "
    "that you have been accepted, that a trial slot is guaranteed, or that "
    "you have enrolled. The research centre will contact you to discuss next steps."
)


class EnquiryCreateRequest(BaseModel):
    trial_id: str | None = None
    site_id: str = Field(..., description="InstitutionSite ID to contact")
    patient_profile_id: str
    preferred_contact_method: str = Field(default="IN_APP")
    patient_message: str | None = Field(None, max_length=2000)
    # Explicit consent fields — both required for submission.
    consent_given: bool = Field(
        ...,
    description="Patient explicitly consents to sharing the information described "
        "in consent_scope.",
    )
    consent_scope: str = Field(
        ...,
        max_length=1000,
        description="Plain-language description of what will be shared with the research centre.",
    )
    consent_purpose: str = Field(
        default="Clinical trial enquiry",
        max_length=200,
    )

    @field_validator("consent_given")
    @classmethod
    def consent_must_be_true(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must explicitly consent before submitting an enquiry.")
        return v


class EnquiryResponse(BaseModel):
    id: str
    patient_profile_id: str
    patient_user_id: str
    institution_id: str
    site_id: str
    trial_id: str | None
    status: str
    preferred_contact_method: str
    patient_message: str | None
    consent_given: bool
    consent_timestamp: datetime | None
    consent_scope: str | None
    consent_purpose: str | None
    submitted_at: datetime | None
    received_at: datetime | None
    closed_at: datetime | None
    withdrawn_at: datetime | None
    created_at: datetime
    # Injected disclaimer
    disclaimer: str = ENQUIRY_DISCLAIMER

    model_config = {"from_attributes": True}


class EnquiryWithdrawRequest(BaseModel):
    note: str | None = Field(None, max_length=500)


class EnquiryStatusUpdateRequest(BaseModel):
    new_status: str = Field(..., description="EnquiryStatus enum value")
    note: str | None = Field(None, max_length=1000)


class EnquiryRespondRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    visible_to_patient: bool = True


class EnquiryMessageResponse(BaseModel):
    id: str
    enquiry_id: str
    sender_user_id: str
    sender_type: str
    body: str
    sent_at: datetime
    visible_to_patient: bool

    model_config = {"from_attributes": True}


class EnquiryStatusHistoryResponse(BaseModel):
    id: str
    enquiry_id: str
    previous_status: str | None
    new_status: str
    changed_by_user_id: str
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
