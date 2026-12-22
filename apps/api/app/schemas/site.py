"""Pydantic schemas for research-centre (site) discovery.

Every response carries an explicit verification status and a reminder that a
registry listing does **not** confirm that a centre is currently recruiting or
has an open place. Coordinates are only ever populated from a verified geocoding
result — never invented.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    GeocodeStatus,
    HospitalAvailabilityStatus,
    SiteVerificationStatus,
)
from app.schemas.trial import TrialSummaryResponse

# Human-readable meaning of each verification state. Mirrors the enum docstrings
# so the API, docs and UI describe the states identically.
SITE_VERIFICATION_STATE_MEANINGS: dict[str, str] = {
    SiteVerificationStatus.UNVERIFIED.value: (
        "The site exists on the trial record but has not been tied back to a "
        "registry listing or any authoritative source."
    ),
    SiteVerificationStatus.REGISTRY_REPORTED.value: (
        "The site was listed by the source registry feed. This does NOT confirm "
        "the centre is enrolling now, nor that it participates beyond the registry "
        "listing."
    ),
    SiteVerificationStatus.SOURCE_CONFIRMED.value: (
        "The site was re-confirmed against an authoritative source (for example the "
        "registry's own study/site page) after ingestion."
    ),
    SiteVerificationStatus.MANUALLY_VERIFIED.value: (
        "An authorised operator confirmed the site through a verification "
        "workflow, recorded with its method, source and timestamp."
    ),
    SiteVerificationStatus.STALE.value: (
        "The site's verification is outdated and should be re-checked."
    ),
}

SITE_AVAILABILITY_NOTICE = (
    "A registry listing does not mean a centre is currently recruiting, and "
    "trial-level or centre-level recruiting does not confirm that this specific "
    "hospital has an open place. Hospital-level participant availability remains "
    "UNVERIFIED unless confirmed through an authorised source. Proximity is not "
    "evidence of clinical eligibility."
)


class ResearchSiteResponse(BaseModel):
    """A research centre (site) with provenance, coordinates and verification."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    trial_id: str
    site_key: str

    research_centre_name: str | None = None
    facility_name: str | None = None
    address_lines: list[str] = Field(default_factory=list)
    # Single-line, human-readable address assembled from the parts above.
    address: str = ""
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None

    latitude: float | None = None
    longitude: float | None = None
    # True only when both coordinates are present and within valid ranges.
    has_coordinates: bool = False
    # Populated only when the caller supplied coordinates (e.g. /sites/nearby).
    distance_km: float | None = None

    # Site-level status as reported by the registry (may be absent).
    registry_site_status: str | None = None
    # Hospital-level participant availability — ALWAYS UNVERIFIED unless an
    # authorised source has confirmed it.
    hospital_availability_status: str = HospitalAvailabilityStatus.UNVERIFIED.value
    availability_verified_at: datetime | None = None

    # Site-record verification (how trustworthy the record is) — NOT an
    # availability signal.
    verification_status: str = SiteVerificationStatus.UNVERIFIED.value
    verification_method: str | None = None
    verification_source: str | None = None
    verified_at: datetime | None = None

    registry_source: str | None = None
    source_url: str | None = None
    registry_last_updated_date: date | None = None
    last_verified_at: datetime | None = None

    geocode_status: str = GeocodeStatus.PENDING.value

    contacts: list[dict[str, Any]] = Field(default_factory=list)

    availability_notice: str = SITE_AVAILABILITY_NOTICE


class NearbySiteResponse(ResearchSiteResponse):
    """A research centre returned by a radius search (always carries a distance)."""

    distance_km: float = Field(description="Great-circle distance from the query point, in km.")


class NearbySitesMeta(BaseModel):
    """Metadata describing the origin and radius of a nearby search."""

    latitude: float
    longitude: float
    radius_km: float
    limit: int
    returned: int
    total: int
    sort: str = "distance"


class NearbySitesResponse(BaseModel):
    """Envelope for a nearby research-centre search."""

    meta: NearbySitesMeta
    items: list[NearbySiteResponse] = Field(default_factory=list)
    applied_filters: dict[str, str] = Field(default_factory=dict)
    notice: str = SITE_AVAILABILITY_NOTICE


class SiteTrialsResponse(BaseModel):
    """Trials associated with a single research centre."""

    site_id: str
    research_centre_name: str | None = None
    address: str = ""
    verification_status: str
    trials: list[TrialSummaryResponse] = Field(default_factory=list)
    notice: str = SITE_AVAILABILITY_NOTICE


class SiteVerificationUpdateRequest(BaseModel):
    """Authorised request to change a site's verification state."""

    verification_status: SiteVerificationStatus
    verification_method: str = Field(
        max_length=64,
        description="How the verification was performed (e.g. 'phone_call', 'registry_page').",
    )
    verification_source: str | None = Field(
        default=None, max_length=512, description="Authoritative source used to verify."
    )


class SiteVerificationStateInfo(BaseModel):
    """Description of a single verification state (documentation endpoint)."""

    status: str
    meaning: str


__all__ = [
    "SITE_AVAILABILITY_NOTICE",
    "SITE_VERIFICATION_STATE_MEANINGS",
    "NearbySiteResponse",
    "NearbySitesMeta",
    "NearbySitesResponse",
    "ResearchSiteResponse",
    "SiteTrialsResponse",
    "SiteVerificationStateInfo",
    "SiteVerificationUpdateRequest",
]
