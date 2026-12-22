"""Internal data-freshness classification for stored trial records.

Freshness describes how recently TrialBridge has been able to align a stored
record with its source registry. It is an *internal data-quality* signal and is
never a medical, recruitment, or participant-availability status.

The classification is derived exclusively from timestamps that genuinely exist
on the record (registry last-updated date and the internal last-checked time).
No timestamp is invented: when the registry does not report a last-updated
date, the record is treated as needing revalidation rather than assumed fresh.
"""

from __future__ import annotations

from datetime import date, datetime

from app.models.enums import FreshnessStatus
from app.models.trial import Trial

DEFAULT_FRESH_DAYS = 30
DEFAULT_REVALIDATION_DAYS = 120

FRESHNESS_EXPLANATIONS: dict[FreshnessStatus, str] = {
    FreshnessStatus.FRESH: (
        "The stored record was aligned with its source registry recently."
    ),
    FreshnessStatus.NEEDS_REVALIDATION: (
        "The registry record is ageing or its last-updated date is unavailable; "
        "schedule a re-check before relying on it."
    ),
    FreshnessStatus.STALE: (
        "The registry record has not been updated for a long time; treat its "
        "details as likely outdated until revalidated."
    ),
    FreshnessStatus.SOURCE_UNAVAILABLE: (
        "The source registry could not be reached during the last synchronization "
        "attempt, so the stored copy may be out of date."
    ),
}


def classify_freshness(
    *,
    registry_last_updated_date: date | None,
    now: datetime,
    source_available: bool = True,
    fresh_days: int = DEFAULT_FRESH_DAYS,
    revalidation_days: int = DEFAULT_REVALIDATION_DAYS,
) -> FreshnessStatus:
    """Classify a record's data freshness from its registry last-updated date.

    Rules (in order):
    1. If the source registry is currently unreachable -> ``SOURCE_UNAVAILABLE``.
    2. If the registry reports no last-updated date -> ``NEEDS_REVALIDATION``
       (freshness cannot be confirmed; it is never assumed).
    3. Age <= ``fresh_days`` -> ``FRESH``.
    4. Age <= ``revalidation_days`` -> ``NEEDS_REVALIDATION``.
    5. Otherwise -> ``STALE``.
    """
    if not source_available:
        return FreshnessStatus.SOURCE_UNAVAILABLE
    if registry_last_updated_date is None:
        return FreshnessStatus.NEEDS_REVALIDATION

    age_days = (now.date() - registry_last_updated_date).days
    if age_days < 0:
        # Future-dated registry updates are treated as fresh rather than invalid.
        age_days = 0
    if age_days <= fresh_days:
        return FreshnessStatus.FRESH
    if age_days <= revalidation_days:
        return FreshnessStatus.NEEDS_REVALIDATION
    return FreshnessStatus.STALE


def classify_trial_freshness(
    trial: Trial,
    *,
    now: datetime,
    source_available: bool = True,
    fresh_days: int = DEFAULT_FRESH_DAYS,
    revalidation_days: int = DEFAULT_REVALIDATION_DAYS,
) -> FreshnessStatus:
    """Classify a persisted trial's freshness using its registry last-updated date."""
    return classify_freshness(
        registry_last_updated_date=trial.registry_last_updated_date,
        now=now,
        source_available=source_available,
        fresh_days=fresh_days,
        revalidation_days=revalidation_days,
    )
