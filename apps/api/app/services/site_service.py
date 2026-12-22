"""Application service for research-centre discovery and verification.

This service is read-mostly and complements the existing trial search and patient
matching services — it never replaces them. Every response states the site's
verification status explicitly and repeats that a registry listing does not
confirm availability, so unverified centres are never presented as confirmed.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.base import utc_now
from app.models.enums import GeocodeStatus, SiteVerificationStatus
from app.models.trial import TrialLocation
from app.repositories.site_repository import SiteFilters, SiteRepository
from app.repositories.trial_repository import TrialRepository
from app.schemas.common import PaginatedResponse
from app.schemas.site import (
    NearbySiteResponse,
    NearbySitesMeta,
    NearbySitesResponse,
    ResearchSiteResponse,
    SiteTrialsResponse,
)
from app.schemas.trial import TrialSummaryResponse
from app.services.geo import is_valid_coordinates
from app.services.site_normalization import format_address

# Verification states that represent a positive, human/authoritative confirmation.
_DURABLE_STATES = frozenset(
    {
        SiteVerificationStatus.SOURCE_CONFIRMED.value,
        SiteVerificationStatus.MANUALLY_VERIFIED.value,
    }
)


def _as_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return None


class SiteService:
    """Read-side service translating research-centre ORM rows to API schemas."""

    def __init__(self, session: Session, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.site_repo = SiteRepository(session)
        self.trial_repo = TrialRepository(session)

    # ------------------------------------------------------------------
    # Verification helpers
    # ------------------------------------------------------------------
    def effective_verification_status(self, location: TrialLocation) -> str:
        """Return the site's verification state, downgrading outdated records.

        A previously verified site whose confirmation is older than the configured
        threshold is reported as ``STALE`` so the UI never shows an out-of-date
        confirmation as current. The stored state is left untouched.
        """
        stored = location.verification_status or SiteVerificationStatus.UNVERIFIED.value
        if stored == SiteVerificationStatus.STALE.value:
            return stored
        reference: datetime | None = None
        if stored in _DURABLE_STATES:
            reference = _as_datetime(location.verified_at)
        if reference is None:
            reference = _as_datetime(location.updated_at) or _as_datetime(location.created_at)
        if reference is None:
            return stored
        age_days = (utc_now() - reference).total_seconds() / 86400.0
        if age_days > self.settings.site_verification_stale_days:
            return SiteVerificationStatus.STALE.value
        return stored

    # ------------------------------------------------------------------
    # Mapping
    # ------------------------------------------------------------------
    def _to_response(
        self, location: TrialLocation, *, distance_km: float | None = None
    ) -> ResearchSiteResponse:
        has_coordinates = is_valid_coordinates(location.latitude, location.longitude)
        payload = {
            "id": location.id,
            "trial_id": location.trial_id,
            "site_key": location.site_key or "",
            "research_centre_name": location.facility_name,
            "facility_name": location.facility_name,
            "address_lines": list(location.address_lines or []),
            "address": format_address(
                facility_name=location.facility_name,
                address_lines=location.address_lines,
                city=location.city,
                state=location.state,
                postal_code=location.postal_code,
                country=location.country,
            ),
            "city": location.city,
            "state": location.state,
            "postal_code": location.postal_code,
            "country": location.country,
            "latitude": float(location.latitude) if has_coordinates else None,
            "longitude": float(location.longitude) if has_coordinates else None,
            "has_coordinates": has_coordinates,
            "distance_km": round(distance_km, 3) if distance_km is not None else None,
            "registry_site_status": location.registry_site_status,
            "hospital_availability_status": location.hospital_availability_status,
            "availability_verified_at": location.availability_verified_at,
            "verification_status": self.effective_verification_status(location),
            "verification_method": location.verification_method,
            "verification_source": location.verification_source,
            "verified_at": location.verified_at,
            "registry_source": location.registry_source,
            "source_url": location.source_url,
            "registry_last_updated_date": location.registry_last_updated_date,
            "last_verified_at": location.verified_at,
            "geocode_status": location.geocode_status or GeocodeStatus.PENDING.value,
            "contacts": list(location.contacts or []),
        }
        if distance_km is not None:
            return NearbySiteResponse(**payload)
        return ResearchSiteResponse(**payload)

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------
    def list_sites(
        self,
        filters: SiteFilters,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[ResearchSiteResponse]:
        locations, total = self.site_repo.list_sites(filters, page=page, page_size=page_size)
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse(
            items=[self._to_response(location) for location in locations],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_site(self, site_id: str) -> ResearchSiteResponse | None:
        location = self.site_repo.get_site(site_id)
        if location is None:
            return None
        return self._to_response(location)

    def nearby(
        self,
        *,
        latitude: float,
        longitude: float,
        radius_km: float,
        filters: SiteFilters,
        limit: int,
    ) -> NearbySitesResponse:
        measured, total = self.site_repo.nearby(
            latitude,
            longitude,
            radius_km=radius_km,
            filters=filters,
            limit=limit,
        )
        items = [
            self._to_response(location, distance_km=distance) for location, distance in measured
        ]
        applied: dict[str, str] = {}
        if filters.country:
            applied["country"] = filters.country
        if filters.state:
            applied["state"] = filters.state
        if filters.city:
            applied["city"] = filters.city
        if filters.recruitment_status:
            applied["recruitment_status"] = filters.recruitment_status
        if filters.study_phase:
            applied["phase"] = filters.study_phase
        return NearbySitesResponse(
            meta=NearbySitesMeta(
                latitude=latitude,
                longitude=longitude,
                radius_km=round(radius_km, 3),
                limit=limit,
                returned=len(items),
                total=total,
            ),
            items=[item for item in items if isinstance(item, NearbySiteResponse)],
            applied_filters=applied,
        )

    def trials_for_site(self, site_id: str) -> SiteTrialsResponse | None:
        location = self.site_repo.get_site(site_id)
        if location is None:
            return None
        trials: list[TrialSummaryResponse] = []
        trial = location.trial
        if trial is not None:
            trials.append(self._trial_summary(trial))
        return SiteTrialsResponse(
            site_id=location.id,
            research_centre_name=location.facility_name,
            address=format_address(
                facility_name=location.facility_name,
                address_lines=location.address_lines,
                city=location.city,
                state=location.state,
                postal_code=location.postal_code,
                country=location.country,
            ),
            verification_status=self.effective_verification_status(location),
            trials=trials,
        )

    def sites_for_trial(self, registry_id: str) -> list[ResearchSiteResponse] | None:
        locations = self.site_repo.sites_for_trial_registry_id(registry_id)
        if locations is None:
            return None
        return [self._to_response(location) for location in locations]

    # ------------------------------------------------------------------
    # Authorised verification updates
    # ------------------------------------------------------------------
    def update_verification(
        self,
        site_id: str,
        *,
        verification_status: SiteVerificationStatus,
        verification_method: str,
        verification_source: str | None = None,
    ) -> ResearchSiteResponse | None:
        """Update a site's verification state (authorised operators only).

        Changing the verification state records *who verified the record and by
        which method*; it does NOT confirm hospital-level availability. Participant
        availability remains UNVERIFIED and is tracked separately.
        """
        location = self.site_repo.get_site(site_id)
        if location is None:
            return None
        location.verification_status = verification_status.value
        location.verification_method = verification_method
        location.verification_source = verification_source
        location.verified_at = utc_now()
        self.session.flush()
        return self._to_response(location)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _trial_summary(self, trial) -> TrialSummaryResponse:
        countries = sorted({loc.country for loc in trial.locations if loc.country})
        return TrialSummaryResponse(
            id=trial.id,
            registry_source=trial.registry_source,
            registry_id=trial.registry_id,
            official_title=trial.official_title,
            brief_title=trial.brief_title,
            brief_summary=trial.brief_summary,
            conditions=trial.conditions,
            study_type=trial.study_type,
            study_phase=trial.study_phase,
            phases=trial.phases,
            recruitment_status=trial.recruitment_status,
            raw_status=trial.raw_status,
            countries=countries,
            location_count=len(trial.locations),
            start_date_raw=trial.start_date_raw,
            completion_date_raw=trial.completion_date_raw,
            registry_last_updated_raw=trial.registry_last_updated_raw,
            last_fetched_at=trial.last_fetched_at,
            registry_url=trial.registry_url,
            freshness=None,
        )


__all__ = ["SiteService"]
