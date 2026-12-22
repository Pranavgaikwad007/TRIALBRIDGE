"""Repository for querying research-centre (``TrialLocation``) records.

All geographic work is done in a portable way: a cheap bounding-box pre-filter is
applied in SQL (an index-friendly range scan) and the exact Haversine distance is
then computed in Python. This avoids depending on PostgreSQL/PostGIS-specific
``earthdistance`` functions, so the same queries run against the SQLite database
used in tests.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.enums import SiteVerificationStatus
from app.models.trial import Trial, TrialLocation
from app.services.geo import bounding_box, haversine_km


@dataclass(frozen=True)
class SiteFilters:
    """Composable, explicit filters for research-centre discovery."""

    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    registry_source: str | None = None
    # Trial-level filters (a site belongs to a trial whose status/phase applies to
    # the *trial*, not to the individual centre's availability).
    recruitment_status: str | None = None
    study_phase: str | None = None
    verification_status: str | None = None
    # ``True`` restricts to sites that have usable coordinates; ``False`` to those
    # that do not; ``None`` applies no restriction.
    has_coordinates: bool | None = None


class SiteRepository:
    """Encapsulates persistence/query logic for research centres."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Query construction
    # ------------------------------------------------------------------
    def _apply_filters(self, stmt, filters: SiteFilters):
        if filters.city:
            stmt = stmt.where(TrialLocation.city.ilike(f"%{filters.city.strip()}%"))
        if filters.state:
            stmt = stmt.where(TrialLocation.state.ilike(f"%{filters.state.strip()}%"))
        if filters.country:
            stmt = stmt.where(TrialLocation.country.ilike(f"%{filters.country.strip()}%"))
        if filters.postal_code:
            stmt = stmt.where(TrialLocation.postal_code.ilike(f"%{filters.postal_code.strip()}%"))
        if filters.registry_source:
            stmt = stmt.where(
                func.lower(TrialLocation.registry_source)
                == filters.registry_source.strip().lower()
            )
        if filters.recruitment_status:
            stmt = stmt.where(Trial.recruitment_status == filters.recruitment_status.strip().upper())
        if filters.study_phase:
            stmt = stmt.where(cast(Trial.phases, String).ilike(f"%{filters.study_phase.strip()}%"))
        if filters.verification_status:
            stmt = stmt.where(TrialLocation.verification_status == filters.verification_status)
        if filters.has_coordinates is True:
            stmt = stmt.where(
                TrialLocation.latitude.is_not(None), TrialLocation.longitude.is_not(None)
            )
        elif filters.has_coordinates is False:
            stmt = stmt.where(
                (TrialLocation.latitude.is_(None)) | (TrialLocation.longitude.is_(None))
            )
        return stmt

    def _base_query(self, filters: SiteFilters):
        return self._apply_filters(
            select(TrialLocation).join(Trial, Trial.id == TrialLocation.trial_id), filters
        )

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def list_sites(
        self,
        filters: SiteFilters,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TrialLocation], int]:
        stmt = self._base_query(filters)
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self.session.execute(count_stmt).scalar_one())
        offset = (page - 1) * page_size
        items_stmt = (
            stmt.options(selectinload(TrialLocation.trial))
            .order_by(
                TrialLocation.country.asc().nullslast(),
                TrialLocation.city.asc().nullslast(),
                TrialLocation.facility_name.asc().nullslast(),
                TrialLocation.id.asc(),
            )
            .offset(offset)
            .limit(page_size)
        )
        items = list(self.session.execute(items_stmt).scalars().all())
        return items, total

    def get_site(self, site_id: str) -> TrialLocation | None:
        stmt = (
            select(TrialLocation)
            .where(TrialLocation.id == site_id)
            .options(selectinload(TrialLocation.trial))
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def list_sites_for_trial(self, trial_id: str) -> list[TrialLocation]:
        stmt = (
            select(TrialLocation)
            .where(TrialLocation.trial_id == trial_id)
            .order_by(
                TrialLocation.country.asc().nullslast(),
                TrialLocation.city.asc().nullslast(),
                TrialLocation.facility_name.asc().nullslast(),
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def sites_for_trial_registry_id(self, registry_id: str) -> list[TrialLocation] | None:
        """Return a trial's sites by registry id, or ``None`` when absent."""
        trial = self.session.execute(
            select(Trial)
            .where(func.upper(Trial.registry_id) == registry_id.strip().upper())
            .options(selectinload(Trial.locations))
        ).scalar_one_or_none()
        if trial is None:
            return None
        return list(trial.locations)

    def nearby(
        self,
        latitude: float,
        longitude: float,
        *,
        radius_km: float,
        filters: SiteFilters,
        limit: int,
    ) -> tuple[list[tuple[TrialLocation, float]], int]:
        """Return sites within ``radius_km`` sorted by distance, plus the total.

        The bounding box is applied in SQL; the exact distance and radius filter
        are computed in Python. Sites without coordinates are excluded (their
        distance is unknown — never guessed).
        """
        min_lat, max_lat, min_lon, max_lon = bounding_box(latitude, longitude, radius_km)
        stmt = (
            self._base_query(filters)
            .where(
                TrialLocation.latitude.is_not(None),
                TrialLocation.longitude.is_not(None),
                TrialLocation.latitude >= min_lat,
                TrialLocation.latitude <= max_lat,
                TrialLocation.longitude >= min_lon,
                TrialLocation.longitude <= max_lon,
            )
            .options(selectinload(TrialLocation.trial))
        )
        candidates = list(self.session.execute(stmt).scalars().all())

        measured: list[tuple[TrialLocation, float]] = []
        for location in candidates:
            distance = haversine_km(
                latitude, longitude, float(location.latitude), float(location.longitude)
            )
            if distance <= radius_km:
                measured.append((location, distance))
        measured.sort(key=lambda pair: (pair[1], pair[0].facility_name or "", pair[0].id))
        return measured[:limit], len(measured)

    def count_sites(self, filters: SiteFilters) -> int:
        stmt = self._base_query(filters)
        return int(self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())

    def list_sites_by_ids(self, site_ids: Sequence[str]) -> list[TrialLocation]:
        if not site_ids:
            return []
        stmt = (
            select(TrialLocation)
            .where(TrialLocation.id.in_(list(site_ids)))
            .options(selectinload(TrialLocation.trial))
        )
        return list(self.session.execute(stmt).scalars().all())

    def registry_reported_status(self) -> str:
        """Convenience accessor for the default ingested verification state."""
        return SiteVerificationStatus.REGISTRY_REPORTED.value
