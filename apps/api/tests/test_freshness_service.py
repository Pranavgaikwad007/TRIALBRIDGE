"""Tests for internal data-freshness classification."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.models.enums import FreshnessStatus
from app.models.trial import Trial
from app.services.freshness_service import (
    DEFAULT_FRESH_DAYS,
    DEFAULT_REVALIDATION_DAYS,
    FRESHNESS_EXPLANATIONS,
    classify_freshness,
    classify_trial_freshness,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


def test_source_unavailable_takes_precedence_over_dates() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date(),
        now=NOW,
        source_available=False,
    )
    assert status == FreshnessStatus.SOURCE_UNAVAILABLE


def test_missing_last_updated_date_needs_revalidation() -> None:
    status = classify_freshness(registry_last_updated_date=None, now=NOW)
    assert status == FreshnessStatus.NEEDS_REVALIDATION


def test_recent_update_is_fresh() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=5),
        now=NOW,
    )
    assert status == FreshnessStatus.FRESH


def test_medium_age_needs_revalidation() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=60),
        now=NOW,
    )
    assert status == FreshnessStatus.NEEDS_REVALIDATION


def test_old_update_is_stale() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=DEFAULT_REVALIDATION_DAYS + 1),
        now=NOW,
    )
    assert status == FreshnessStatus.STALE


def test_threshold_boundaries_are_inclusive() -> None:
    exactly_fresh = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=DEFAULT_FRESH_DAYS),
        now=NOW,
    )
    just_over_fresh = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=DEFAULT_FRESH_DAYS + 1),
        now=NOW,
    )
    exactly_revalidatable = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=DEFAULT_REVALIDATION_DAYS),
        now=NOW,
    )
    just_over_revalidation = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=DEFAULT_REVALIDATION_DAYS + 1),
        now=NOW,
    )
    assert exactly_fresh == FreshnessStatus.FRESH
    assert just_over_fresh == FreshnessStatus.NEEDS_REVALIDATION
    assert exactly_revalidatable == FreshnessStatus.NEEDS_REVALIDATION
    assert just_over_revalidation == FreshnessStatus.STALE


def test_future_dated_update_is_treated_as_fresh() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date() + timedelta(days=3),
        now=NOW,
    )
    assert status == FreshnessStatus.FRESH


def test_custom_thresholds_are_honoured() -> None:
    status = classify_freshness(
        registry_last_updated_date=NOW.date() - timedelta(days=10),
        now=NOW,
        fresh_days=5,
        revalidation_days=20,
    )
    assert status == FreshnessStatus.NEEDS_REVALIDATION


def test_classify_trial_freshness_uses_registry_last_updated_date() -> None:
    trial = Trial(
        registry_source="clinicaltrials_gov",
        registry_id="NCT00000001",
        official_title="Mock",
        content_hash="hash",
        registry_url="https://clinicaltrials.gov/study/NCT00000001",
        registry_last_updated_date=date(2026, 12, 20),
    )
    status = classify_trial_freshness(trial, now=NOW)
    assert status == FreshnessStatus.FRESH


def test_every_status_has_an_explanation() -> None:
    assert set(FRESHNESS_EXPLANATIONS) == set(FreshnessStatus)
    assert all(text for text in FRESHNESS_EXPLANATIONS.values())
