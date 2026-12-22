"""Repository for persisting and querying normalized clinical trials."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from sqlalchemy import String, cast, exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.enums import HospitalAvailabilityStatus
from app.models.registry_sync import RegistrySource
from app.models.trial import Trial, TrialLocation, TrialStatusHistory
from app.models.trial_intelligence import TrialChangeHistory, TrialSource
from app.schemas.trial import NormalizedTrial
from app.services.change_detection import detect_changes

UpsertAction = Literal["inserted", "updated", "unchanged"]

# Fallback display names used only when a registry source row does not yet exist
# (the ingestion service normally seeds these via RegistrySyncRepository).
_REGISTRY_DISPLAY_NAMES: dict[str, str] = {
    "clinicaltrials_gov": "ClinicalTrials.gov",
    "ctri": "Clinical Trials Registry - India (CTRI)",
    "who_ictrp": "WHO ICTRP",
}


class TrialRepository:
    """Encapsulates SQLAlchemy persistence and queries for Trial records."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def _ensure_registry_source(self, registry_code: str) -> None:
        """Ensure a registry_sources row exists so trial_sources FK inserts are valid."""
        if self.session.get(RegistrySource, registry_code) is None:
            self.session.add(
                RegistrySource(
                    code=registry_code,
                    display_name=_REGISTRY_DISPLAY_NAMES.get(registry_code, registry_code),
                    base_url="",
                    is_enabled=True,
                )
            )
            self.session.flush()

    def get_by_registry_id(
        self,
        registry_id: str,
        *,
        registry_source: str | None = None,
        include_relations: bool = True,
    ) -> Trial | None:
        stmt = select(Trial).where(func.upper(Trial.registry_id) == registry_id.strip().upper())
        if registry_source:
            stmt = stmt.where(Trial.registry_source == registry_source)
        if include_relations:
            stmt = stmt.options(
                selectinload(Trial.locations),
                selectinload(Trial.status_history),
                selectinload(Trial.sources),
                selectinload(Trial.change_history),
            )
        return self.session.execute(stmt).scalar_one_or_none()

    def _link_source(self, trial: Trial, normalized: NormalizedTrial) -> None:
        """Create or refresh the trial_sources provenance row for this registration."""
        now = utc_now()
        existing_source = next(
            (
                source
                for source in trial.sources
                if source.registry_code == normalized.registry_source
                and source.registry_id == normalized.registry_id
            ),
            None,
        )
        if existing_source is None:
            # Append through the relationship (not session.add) so the in-memory
            # collection stays consistent across repeated upserts in one session.
            trial.sources.append(
                TrialSource(
                    registry_code=normalized.registry_source,
                    registry_id=normalized.registry_id,
                    source_url=normalized.registry_url,
                    is_primary=True,
                    source_last_updated_date=normalized.registry_last_updated_date,
                    first_seen_at=now,
                    last_seen_at=now,
                )
            )
            return
        existing_source.source_url = normalized.registry_url
        existing_source.source_last_updated_date = normalized.registry_last_updated_date
        existing_source.last_seen_at = now

    def upsert(
        self,
        normalized: NormalizedTrial,
        *,
        sync_run_id: str | None = None,
    ) -> tuple[Trial, UpsertAction]:
        """Insert a new trial, update when content changes, or mark unchanged."""
        now = utc_now()
        self._ensure_registry_source(normalized.registry_source)
        existing = self.get_by_registry_id(
            normalized.registry_id,
            registry_source=normalized.registry_source,
            include_relations=True,
        )

        if existing is None:
            trial = Trial(
                registry_source=normalized.registry_source,
                registry_id=normalized.registry_id,
                secondary_ids=normalized.secondary_ids,
                brief_title=normalized.brief_title,
                official_title=normalized.official_title,
                brief_summary=normalized.brief_summary,
                detailed_description=normalized.detailed_description,
                conditions=normalized.conditions,
                keywords=normalized.keywords,
                interventions=normalized.interventions,
                study_type=normalized.study_type,
                study_phase=normalized.study_phase,
                phases=normalized.phases,
                recruitment_status=normalized.recruitment_status.value,
                raw_status=normalized.raw_status,
                why_stopped=normalized.why_stopped,
                eligibility_criteria_raw=normalized.eligibility_criteria_raw,
                inclusion_criteria=normalized.inclusion_criteria,
                exclusion_criteria=normalized.exclusion_criteria,
                sex=normalized.sex,
                minimum_age=normalized.minimum_age,
                maximum_age=normalized.maximum_age,
                healthy_volunteers=normalized.healthy_volunteers,
                std_ages=normalized.std_ages,
                enrollment_count=normalized.enrollment_count,
                enrollment_type=normalized.enrollment_type,
                lead_sponsor_name=normalized.lead_sponsor_name,
                lead_sponsor_class=normalized.lead_sponsor_class,
                collaborators=normalized.collaborators,
                central_contacts=[c.model_dump() for c in normalized.central_contacts],
                overall_officials=normalized.overall_officials,
                start_date=normalized.start_date,
                start_date_raw=normalized.start_date_raw,
                start_date_type=normalized.start_date_type,
                primary_completion_date=normalized.primary_completion_date,
                primary_completion_date_raw=normalized.primary_completion_date_raw,
                primary_completion_date_type=normalized.primary_completion_date_type,
                completion_date=normalized.completion_date,
                completion_date_raw=normalized.completion_date_raw,
                completion_date_type=normalized.completion_date_type,
                registry_first_posted_date=normalized.registry_first_posted_date,
                registry_last_updated_date=normalized.registry_last_updated_date,
                registry_last_updated_raw=normalized.registry_last_updated_raw,
                registry_status_verified_date=normalized.registry_status_verified_date,
                has_results=normalized.has_results,
                registry_url=normalized.registry_url,
                last_fetched_at=now,
                last_ingested_at=now,
                content_hash=normalized.content_hash,
                raw_payload=normalized.raw_payload,
            )
            self.session.add(trial)
            self.session.flush()

            for loc in normalized.locations:
                self.session.add(
                    TrialLocation(
                        trial_id=trial.id,
                        facility_name=loc.facility_name,
                        city=loc.city,
                        state=loc.state,
                        postal_code=loc.postal_code,
                        country=loc.country,
                        latitude=loc.latitude,
                        longitude=loc.longitude,
                        registry_site_status=loc.registry_site_status,
                        hospital_availability_status=HospitalAvailabilityStatus.UNVERIFIED.value,
                        contacts=[c.model_dump() for c in loc.contacts],
                    )
                )

            self.session.add(
                TrialStatusHistory(
                    trial_id=trial.id,
                    previous_status=None,
                    new_status=normalized.recruitment_status.value,
                    registry_last_updated_date=normalized.registry_last_updated_date,
                    sync_run_id=sync_run_id,
                    note="Initial ingestion from registry.",
                    changed_at=now,
                )
            )
            self.session.flush()
            self._link_source(trial, normalized)
            self.session.flush()
            return trial, "inserted"

        # Always record the latest successful fetch timestamp.
        existing.last_fetched_at = now
        if existing.content_hash == normalized.content_hash:
            self._link_source(existing, normalized)
            self.session.flush()
            return existing, "unchanged"

        previous_status = existing.recruitment_status
        new_status = normalized.recruitment_status.value
        # Diff substantive fields BEFORE mutating the ORM object so previous
        # values reflect the stored record.
        changes = detect_changes(existing, normalized)

        existing.secondary_ids = normalized.secondary_ids
        existing.brief_title = normalized.brief_title
        existing.official_title = normalized.official_title
        existing.brief_summary = normalized.brief_summary
        existing.detailed_description = normalized.detailed_description
        existing.conditions = normalized.conditions
        existing.keywords = normalized.keywords
        existing.interventions = normalized.interventions
        existing.study_type = normalized.study_type
        existing.study_phase = normalized.study_phase
        existing.phases = normalized.phases
        existing.recruitment_status = new_status
        existing.raw_status = normalized.raw_status
        existing.why_stopped = normalized.why_stopped
        existing.eligibility_criteria_raw = normalized.eligibility_criteria_raw
        existing.inclusion_criteria = normalized.inclusion_criteria
        existing.exclusion_criteria = normalized.exclusion_criteria
        existing.sex = normalized.sex
        existing.minimum_age = normalized.minimum_age
        existing.maximum_age = normalized.maximum_age
        existing.healthy_volunteers = normalized.healthy_volunteers
        existing.std_ages = normalized.std_ages
        existing.enrollment_count = normalized.enrollment_count
        existing.enrollment_type = normalized.enrollment_type
        existing.lead_sponsor_name = normalized.lead_sponsor_name
        existing.lead_sponsor_class = normalized.lead_sponsor_class
        existing.collaborators = normalized.collaborators
        existing.central_contacts = [c.model_dump() for c in normalized.central_contacts]
        existing.overall_officials = normalized.overall_officials
        existing.start_date = normalized.start_date
        existing.start_date_raw = normalized.start_date_raw
        existing.start_date_type = normalized.start_date_type
        existing.primary_completion_date = normalized.primary_completion_date
        existing.primary_completion_date_raw = normalized.primary_completion_date_raw
        existing.primary_completion_date_type = normalized.primary_completion_date_type
        existing.completion_date = normalized.completion_date
        existing.completion_date_raw = normalized.completion_date_raw
        existing.completion_date_type = normalized.completion_date_type
        existing.registry_first_posted_date = normalized.registry_first_posted_date
        existing.registry_last_updated_date = normalized.registry_last_updated_date
        existing.registry_last_updated_raw = normalized.registry_last_updated_raw
        existing.registry_status_verified_date = normalized.registry_status_verified_date
        existing.has_results = normalized.has_results
        existing.registry_url = normalized.registry_url
        existing.last_ingested_at = now
        existing.content_hash = normalized.content_hash
        existing.raw_payload = normalized.raw_payload

        # Preserve any authorised hospital-level availability verification on matching sites.
        preserved_availability: dict[tuple[str, str, str], tuple[str, object]] = {}
        for old_loc in existing.locations:
            if old_loc.hospital_availability_status != HospitalAvailabilityStatus.UNVERIFIED.value:
                key = (
                    (old_loc.facility_name or "").strip().lower(),
                    (old_loc.city or "").strip().lower(),
                    (old_loc.country or "").strip().lower(),
                )
                preserved_availability[key] = (
                    old_loc.hospital_availability_status,
                    old_loc.availability_verified_at,
                )

        existing.locations.clear()
        self.session.flush()
        for loc in normalized.locations:
            key = (
                (loc.facility_name or "").strip().lower(),
                (loc.city or "").strip().lower(),
                (loc.country or "").strip().lower(),
            )
            availability_status, verified_at = preserved_availability.get(
                key, (HospitalAvailabilityStatus.UNVERIFIED.value, None)
            )
            existing.locations.append(
                TrialLocation(
                    facility_name=loc.facility_name,
                    city=loc.city,
                    state=loc.state,
                    postal_code=loc.postal_code,
                    country=loc.country,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    registry_site_status=loc.registry_site_status,
                    hospital_availability_status=availability_status,
                    availability_verified_at=verified_at,  # type: ignore[arg-type]
                    contacts=[c.model_dump() for c in loc.contacts],
                )
            )

        if previous_status != new_status:
            self.session.add(
                TrialStatusHistory(
                    trial_id=existing.id,
                    previous_status=previous_status,
                    new_status=new_status,
                    registry_last_updated_date=normalized.registry_last_updated_date,
                    sync_run_id=sync_run_id,
                    note="Recruitment status changed during registry synchronization.",
                    changed_at=now,
                )
            )

        for change in changes:
            existing.change_history.append(
                TrialChangeHistory(
                    sync_run_id=sync_run_id,
                    field_name=change.field_name,
                    change_type=change.change_type,
                    previous_value=change.previous_value,
                    new_value=change.new_value,
                    registry_last_updated_date=normalized.registry_last_updated_date,
                    detected_at=now,
                )
            )

        self._link_source(existing, normalized)
        self.session.flush()
        return existing, "updated"

    def list_trials(
        self,
        *,
        query: str | None = None,
        status: str | None = None,
        country: str | None = None,
        city: str | None = None,
        condition: str | None = None,
        phase: str | None = None,
        study_type: str | None = None,
        registry_source: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Trial], int]:
        """Query trials with composable filters and pagination."""
        stmt = select(Trial)
        filters = []

        if registry_source:
            filters.append(Trial.registry_source == registry_source.strip().lower())
        if status:
            filters.append(Trial.recruitment_status == status.strip().upper())
        if study_type:
            filters.append(func.upper(Trial.study_type) == study_type.strip().upper())
        if phase:
            phase_pattern = f"%{phase.strip()}%"
            filters.append(cast(Trial.phases, String).ilike(phase_pattern))
        if condition:
            cond_pattern = f"%{condition.strip()}%"
            filters.append(
                or_(
                    cast(Trial.conditions, String).ilike(cond_pattern),
                    Trial.official_title.ilike(cond_pattern),
                    Trial.brief_title.ilike(cond_pattern),
                )
            )
        if country or city:
            loc_conditions = [TrialLocation.trial_id == Trial.id]
            if country:
                loc_conditions.append(TrialLocation.country.ilike(f"%{country.strip()}%"))
            if city:
                loc_conditions.append(TrialLocation.city.ilike(f"%{city.strip()}%"))
            filters.append(exists().where(*loc_conditions))
        if query and query.strip():
            q_pattern = f"%{query.strip()}%"
            loc_match = exists().where(
                TrialLocation.trial_id == Trial.id,
                or_(
                    TrialLocation.facility_name.ilike(q_pattern),
                    TrialLocation.city.ilike(q_pattern),
                    TrialLocation.country.ilike(q_pattern),
                ),
            )
            filters.append(
                or_(
                    Trial.registry_id.ilike(q_pattern),
                    Trial.official_title.ilike(q_pattern),
                    Trial.brief_title.ilike(q_pattern),
                    Trial.brief_summary.ilike(q_pattern),
                    cast(Trial.conditions, String).ilike(q_pattern),
                    cast(Trial.keywords, String).ilike(q_pattern),
                    loc_match,
                )
            )

        if filters:
            stmt = stmt.where(*filters)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self.session.execute(count_stmt).scalar_one())

        offset = (page - 1) * page_size
        items_stmt = (
            stmt.options(selectinload(Trial.locations))
            .order_by(
                Trial.registry_last_updated_date.desc().nullslast(),
                Trial.last_fetched_at.desc(),
                Trial.registry_id.asc(),
            )
            .offset(offset)
            .limit(page_size)
        )
        items = list(self.session.execute(items_stmt).scalars().all())
        return items, total

    def get_many_by_ids(self, ids: Sequence[str]) -> list[Trial]:
        """Fetch trials by internal id with their locations eagerly loaded.

        Used by semantic retrieval to resolve vector hits back to the
        authoritative PostgreSQL records. Missing ids are simply omitted.
        """
        if not ids:
            return []
        stmt = select(Trial).where(Trial.id.in_(list(ids))).options(selectinload(Trial.locations))
        return list(self.session.execute(stmt).scalars().all())

    def count_by_registry(self) -> dict[str, int]:
        rows = self.session.execute(
            select(Trial.registry_source, func.count(Trial.id)).group_by(Trial.registry_source)
        ).all()
        return {str(code): int(count) for code, count in rows}
