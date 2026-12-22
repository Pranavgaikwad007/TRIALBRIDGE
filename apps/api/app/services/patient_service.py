"""Service for creating and reading structured patient profiles.

Privacy defaults:

- Only the information required to compare against published registry criteria
  is stored; no direct personal identifiers are required.
- Facts are de-duplicated and every fact carries an explicit source and
  recording time.
- Access is by id only (least privilege); no cross-patient fact queries exist.
"""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.models.eligibility import PatientProfile
from app.repositories.patient_repository import PatientRepository
from app.schemas.patient import (
    PatientFactResponse,
    PatientProfileCreate,
    PatientProfileDetailResponse,
    PatientProfileListResponse,
    PatientProfileResponse,
)


class PatientProfileLimitError(ValueError):
    """Raised when a profile exceeds the configured maximum number of facts."""


class PatientProfileService:
    """Create and read patient profiles and their sourced facts."""

    def __init__(self, session, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.repo = PatientRepository(session)

    # ------------------------------------------------------------------
    def create_profile(self, payload: PatientProfileCreate) -> PatientProfileDetailResponse:
        if len(payload.facts) > self.settings.patient_profile_max_facts:
            raise PatientProfileLimitError(
                f"A patient profile may contain at most "
                f"{self.settings.patient_profile_max_facts} facts."
            )
        profile = self.repo.create_profile(payload)
        self.session.commit()
        return self._to_detail(profile)

    def get_profile(self, profile_id: str) -> PatientProfileDetailResponse | None:
        profile = self.repo.get_profile(profile_id, include_facts=True)
        if profile is None:
            return None
        return self._to_detail(profile)

    def get_profile_model(self, profile_id: str) -> PatientProfile | None:
        return self.repo.get_profile(profile_id, include_facts=True)

    def list_profiles(
        self, *, limit: int = 50, offset: int = 0
    ) -> PatientProfileListResponse:
        profiles, total = self.repo.list_profiles(limit=limit, offset=offset)
        return PatientProfileListResponse(
            items=[self._to_response(profile) for profile in profiles],
            total=total,
        )

    # ------------------------------------------------------------------
    @staticmethod
    def _to_response(profile: PatientProfile) -> PatientProfileResponse:
        return PatientProfileResponse(
            id=profile.id,
            external_ref=profile.external_ref,
            display_label=profile.display_label,
            age_years=profile.age_years,
            date_of_birth=profile.date_of_birth,
            sex=profile.sex,
            country=profile.country,
            city=profile.city,
            region=profile.region,
            source=profile.source,
            notes=profile.notes,
            profile_version=profile.profile_version,
            fact_count=len(profile.facts),
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )

    @classmethod
    def _to_detail(cls, profile: PatientProfile) -> PatientProfileDetailResponse:
        base = cls._to_response(profile)
        return PatientProfileDetailResponse(
            **base.model_dump(),
            facts=[PatientFactResponse.model_validate(fact) for fact in profile.facts],
        )


__all__ = ["PatientProfileLimitError", "PatientProfileService"]
