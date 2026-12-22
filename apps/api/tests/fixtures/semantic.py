"""Helpers for building persisted trial records in semantic-search tests.

These records are synthetic fixtures only and must never be presented as real
clinical trials.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.models.trial import Trial, TrialLocation
from sqlalchemy.orm import Session


def make_trial(
    session: Session,
    *,
    registry_id: str,
    official_title: str,
    brief_summary: str | None = None,
    detailed_description: str | None = None,
    conditions: list[str] | None = None,
    keywords: list[str] | None = None,
    interventions: list[dict[str, Any]] | None = None,
    eligibility_criteria_raw: str | None = None,
    study_phase: str | None = None,
    phases: list[str] | None = None,
    recruitment_status: str = "RECRUITING",
    registry_source: str = "clinicaltrials_gov",
    registry_last_updated_date: date | None = date(2026, 12, 1),
    locations: list[tuple[str, str]] | None = None,
) -> Trial:
    """Persist and return a synthetic trial with optional locations."""
    trial = Trial(
        registry_source=registry_source,
        registry_id=registry_id,
        official_title=official_title,
        brief_summary=brief_summary,
        detailed_description=detailed_description,
        conditions=conditions or [],
        keywords=keywords or [],
        interventions=interventions or [],
        eligibility_criteria_raw=eligibility_criteria_raw,
        study_phase=study_phase,
        phases=phases or [],
        recruitment_status=recruitment_status,
        registry_last_updated_date=registry_last_updated_date,
        registry_url=f"https://clinicaltrials.gov/study/{registry_id}",
        content_hash=f"hash-{registry_id}",
    )
    session.add(trial)
    session.flush()
    for city, country in locations or []:
        session.add(TrialLocation(trial_id=trial.id, city=city, country=country))
    session.flush()
    session.commit()
    return trial


__all__ = ["make_trial"]
