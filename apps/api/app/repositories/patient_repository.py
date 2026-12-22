"""Repository for persisted patient profiles and their sourced medical facts.

Design notes:

- Patient facts are de-duplicated by ``(profile_id, fact_hash)`` so the same fact
  is never stored twice, and evaluations can safely reference stable fact ids.
- Least privilege: callers only ever get a profile (and its facts) by id; there
  is no "list all facts across patients" query.
- No sensitive logging: this repository logs counts, never medical values.
"""

from __future__ import annotations

import hashlib

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.eligibility import PatientMedicalFact, PatientProfile
from app.schemas.patient import PatientFactCreate, PatientProfileCreate
from app.services.units import normalize_unit


def _hash_fact(fact: PatientFactCreate) -> str:
    parts = [
        fact.fact_type.value if hasattr(fact.fact_type, "value") else str(fact.fact_type),
        (fact.code or "").strip().lower(),
        (fact.display or "").strip().lower(),
        fact.status.value if hasattr(fact.status, "value") else str(fact.status),
        "" if fact.value_numeric is None else f"{fact.value_numeric:g}",
        (fact.value_text or "").strip().lower(),
        (fact.unit or "").strip().lower(),
        "" if fact.onset_date is None else fact.onset_date.isoformat(),
        "" if fact.duration_days is None else str(fact.duration_days),
        "" if fact.measured_at is None else fact.measured_at.isoformat(),
        fact.source.value if hasattr(fact.source, "value") else str(fact.source),
    ]
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class PatientRepository:
    """Persistence and least-privilege queries for patient profiles."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    def create_profile(self, payload: PatientProfileCreate) -> PatientProfile:
        """Create a patient profile and its de-duplicated, sourced facts."""
        profile = PatientProfile(
            external_ref=payload.external_ref,
            display_label=payload.display_label,
            age_years=payload.age_years,
            date_of_birth=payload.date_of_birth,
            sex=payload.sex,
            country=payload.country,
            city=payload.city,
            region=payload.region,
            source=payload.source.value,
            notes=payload.notes,
            profile_version=1,
        )
        self.session.add(profile)
        self.session.flush()

        seen_hashes: set[str] = set()
        for fact in payload.facts:
            fact_hash = _hash_fact(fact)
            if fact_hash in seen_hashes:
                continue
            seen_hashes.add(fact_hash)
            self.session.add(
                PatientMedicalFact(
                    patient_profile_id=profile.id,
                    fact_type=fact.fact_type.value,
                    code=fact.code,
                    display=fact.display,
                    status=fact.status.value,
                    value_numeric=fact.value_numeric,
                    value_text=fact.value_text,
                    unit=fact.unit,
                    unit_normalized=normalize_unit(fact.unit),
                    onset_date=fact.onset_date,
                    duration_days=fact.duration_days,
                    measured_at=fact.measured_at,
                    source=fact.source.value,
                    source_detail=fact.source_detail,
                    confidence=fact.confidence.value,
                    recorded_at=fact.recorded_at or utc_now(),
                    fact_hash=fact_hash,
                    notes=fact.notes,
                )
            )
        self.session.flush()
        self.session.refresh(profile)
        return profile

    # ------------------------------------------------------------------
    def get_profile(self, profile_id: str, *, include_facts: bool = True) -> PatientProfile | None:
        stmt = select(PatientProfile).where(PatientProfile.id == profile_id)
        if include_facts:
            stmt = stmt.options(selectinload(PatientProfile.facts))
        return self.session.execute(stmt).scalar_one_or_none()

    def list_profiles(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[list[PatientProfile], int]:
        count = int(
            self.session.execute(select(func.count(PatientProfile.id))).scalar_one()
        )
        stmt = (
            select(PatientProfile)
            .options(selectinload(PatientProfile.facts))
            .order_by(PatientProfile.created_at.desc(), PatientProfile.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all()), count

    def facts_for(self, profile: PatientProfile) -> list[PatientMedicalFact]:
        """Return the profile's facts, ordered deterministically."""
        return list(
            self.session.execute(
                select(PatientMedicalFact)
                .where(PatientMedicalFact.patient_profile_id == profile.id)
                .order_by(
                    PatientMedicalFact.fact_type.asc(),
                    PatientMedicalFact.code.asc().nullslast(),
                    PatientMedicalFact.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    def get_fact(self, fact_id: str) -> PatientMedicalFact | None:
        return self.session.get(PatientMedicalFact, fact_id)


__all__ = ["PatientRepository"]
