"""Field-level change detection between stored trials and freshly normalized records.

The ClinicalTrials.gov API signals *that* a study record changed (via
``LastUpdatePostDate``) but never reports *which* field changed or its previous
value. TrialBridge therefore computes changes itself by building a canonical,
comparable snapshot of the substantive fields it tracks on both the persisted
trial and the incoming normalized payload, then diffing the two snapshots.

Only fields listed in :data:`TRACKED_FIELDS` are considered. A machine-readable
fingerprint is not sufficient on its own — this module turns an opaque "content
hash changed" signal into an auditable, per-field history.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Literal

from app.schemas.trial import NormalizedTrial

if TYPE_CHECKING:
    from app.models.trial import Trial

ChangeType = Literal["added", "updated", "removed"]

# Substantive fields tracked for change history. Stable string keys are stored
# in `trial_change_history.field_name` and never depend on ORM column renames.
TRACKED_FIELDS: tuple[str, ...] = (
    "recruitment_status",
    "title",
    "eligibility_criteria",
    "study_locations",
    "hospital_information",
    "study_phase",
    "study_dates",
    "contact_information",
    "registry_last_updated_date",
)


@dataclass(frozen=True, slots=True)
class FieldChange:
    """A single detected change to a tracked field."""

    field_name: str
    change_type: ChangeType
    previous_value: Any
    new_value: Any


def _normalize_scalar(value: Any) -> Any:
    """Coerce dates to ISO strings so snapshots compare and serialize stably."""
    if isinstance(value, date):
        return value.isoformat()
    return value


def _sorted_location_keys(locations: list[Any]) -> list[dict[str, Any]]:
    """Build a deterministic, comparable representation of trial locations."""
    normalized: list[dict[str, Any]] = [
        {
            "facility_name": loc.facility_name,
            "city": loc.city,
            "state": loc.state,
            "country": loc.country,
        }
        for loc in locations
    ]
    return sorted(
        normalized,
        key=lambda item: (
            item["country"] or "",
            item["city"] or "",
            item["facility_name"] or "",
        ),
    )


def _hospital_information_keys(locations: list[Any]) -> list[dict[str, Any]]:
    """Per-site hospital name and registry-reported site status (informational)."""
    normalized: list[dict[str, Any]] = [
        {"facility_name": loc.facility_name, "registry_site_status": loc.registry_site_status}
        for loc in locations
    ]
    return sorted(normalized, key=lambda item: item["facility_name"] or "")


def _contacts_fingerprint(contacts: list[Any]) -> list[dict[str, Any]]:
    fingerprint: list[dict[str, Any]] = []
    for contact in contacts:
        if hasattr(contact, "model_dump"):
            fingerprint.append(contact.model_dump())
        elif isinstance(contact, dict):
            fingerprint.append(contact)
    return fingerprint


def snapshot_from_normalized(normalized: NormalizedTrial) -> dict[str, Any]:
    """Build the canonical tracked-field snapshot for an incoming record."""
    return {
        "recruitment_status": {
            "normalized": normalized.recruitment_status.value,
            "raw": normalized.raw_status,
        },
        "title": {
            "official_title": normalized.official_title,
            "brief_title": normalized.brief_title,
        },
        "eligibility_criteria": {
            "raw": normalized.eligibility_criteria_raw,
            "inclusion": list(normalized.inclusion_criteria),
            "exclusion": list(normalized.exclusion_criteria),
        },
        "study_locations": _sorted_location_keys(normalized.locations),
        "hospital_information": _hospital_information_keys(normalized.locations),
        "study_phase": {
            "study_phase": normalized.study_phase,
            "phases": list(normalized.phases),
        },
        "study_dates": {
            "start_date_raw": normalized.start_date_raw,
            "start_date_type": normalized.start_date_type,
            "primary_completion_date_raw": normalized.primary_completion_date_raw,
            "primary_completion_date_type": normalized.primary_completion_date_type,
            "completion_date_raw": normalized.completion_date_raw,
            "completion_date_type": normalized.completion_date_type,
        },
        "contact_information": {
            "central_contacts": _contacts_fingerprint(normalized.central_contacts),
            "overall_officials": list(normalized.overall_officials),
        },
        "registry_last_updated_date": _normalize_scalar(normalized.registry_last_updated_date),
    }


def snapshot_from_trial(trial: Trial) -> dict[str, Any]:
    """Build the canonical tracked-field snapshot for a persisted trial.

    The trial's ``locations`` relationship must already be loaded.
    """
    return {
        "recruitment_status": {
            "normalized": trial.recruitment_status,
            "raw": trial.raw_status,
        },
        "title": {
            "official_title": trial.official_title,
            "brief_title": trial.brief_title,
        },
        "eligibility_criteria": {
            "raw": trial.eligibility_criteria_raw,
            "inclusion": list(trial.inclusion_criteria or []),
            "exclusion": list(trial.exclusion_criteria or []),
        },
        "study_locations": _sorted_location_keys(trial.locations),
        "hospital_information": _hospital_information_keys(trial.locations),
        "study_phase": {
            "study_phase": trial.study_phase,
            "phases": list(trial.phases or []),
        },
        "study_dates": {
            "start_date_raw": trial.start_date_raw,
            "start_date_type": trial.start_date_type,
            "primary_completion_date_raw": trial.primary_completion_date_raw,
            "primary_completion_date_type": trial.primary_completion_date_type,
            "completion_date_raw": trial.completion_date_raw,
            "completion_date_type": trial.completion_date_type,
        },
        "contact_information": {
            "central_contacts": _contacts_fingerprint(trial.central_contacts or []),
            "overall_officials": list(trial.overall_officials or []),
        },
        "registry_last_updated_date": _normalize_scalar(trial.registry_last_updated_date),
    }


def _classify_change(previous: Any, current: Any) -> ChangeType:
    if previous is None and current is not None:
        return "added"
    if previous is not None and current is None:
        return "removed"
    return "updated"


def diff_snapshots(
    previous: dict[str, Any],
    current: dict[str, Any],
) -> list[FieldChange]:
    """Return the tracked-field changes between two snapshots.

    Fields with identical values are omitted so unchanged records are never
    reprocessed or over-reported.
    """
    changes: list[FieldChange] = []
    for field_name in TRACKED_FIELDS:
        old_value = previous.get(field_name)
        new_value = current.get(field_name)
        if old_value == new_value:
            continue
        changes.append(
            FieldChange(
                field_name=field_name,
                change_type=_classify_change(old_value, new_value),
                previous_value=old_value,
                new_value=new_value,
            )
        )
    return changes


def detect_changes(trial: Trial, normalized: NormalizedTrial) -> list[FieldChange]:
    """Detect substantive changes between a stored trial and a new record."""
    return diff_snapshots(snapshot_from_trial(trial), snapshot_from_normalized(normalized))
