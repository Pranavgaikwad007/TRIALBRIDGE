"""Tests for synchronization orchestration, incremental watermarks, retries, and read models."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.core.config import Settings
from app.models.enums import SyncRunStatus, SyncTrigger
from app.models.registry_sync import RegistrySource
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.services import sync_service
from app.services.sync_service import (
    build_incremental_search_params,
    get_sync_errors,
    get_sync_history,
    get_sync_status,
    notify_if_failed,
    run_registry_sync,
)
from sqlalchemy.orm import Session

from tests.fixtures.registry_fakes import (
    FakeClinicalTrialsConnector,
    UnsupportedRegistryConnector,
)


def test_build_incremental_search_params_uses_watermark_with_overlap(
    db_session: Session, test_settings: Settings
) -> None:
    repo = RegistrySyncRepository(db_session)
    repo.ensure_default_registries()
    source = db_session.get(RegistrySource, "clinicaltrials_gov")
    assert source is not None
    source.last_successful_sync_at = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)
    db_session.commit()

    params = build_incremental_search_params(db_session, "clinicaltrials_gov", test_settings)
    expected = date(2026, 12, 10) - timedelta(
        days=test_settings.clinicaltrials_incremental_overlap_days
    )
    assert params.updated_since == expected
    assert params.sort == "LastUpdatePostDate:desc"
    assert params.page_size == test_settings.sync_default_page_size


def test_build_incremental_search_params_without_watermark_is_unbounded(
    db_session: Session, test_settings: Settings
) -> None:
    params = build_incremental_search_params(db_session, "clinicaltrials_gov", test_settings)
    assert params.updated_since is None


def test_run_registry_sync_inserts_and_marks_registry_successful(
    db_session: Session, test_settings: Settings
) -> None:
    connector = FakeClinicalTrialsConnector()
    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=connector,
        retry_attempts=0,
    )
    assert run.status == SyncRunStatus.COMPLETED.value
    assert run.inserted_count == 1
    assert run.trigger == SyncTrigger.MANUAL.value

    source = db_session.get(RegistrySource, "clinicaltrials_gov")
    assert source is not None
    assert source.last_successful_sync_at is not None


def test_run_registry_sync_scheduled_trigger_is_recorded(
    db_session: Session, test_settings: Settings
) -> None:
    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        trigger=SyncTrigger.SCHEDULED,
        connector=FakeClinicalTrialsConnector(),
        retry_attempts=0,
    )
    assert run.trigger == SyncTrigger.SCHEDULED.value


def test_run_registry_sync_retries_with_exponential_backoff_then_succeeds(
    db_session: Session, test_settings: Settings
) -> None:
    connector = FakeClinicalTrialsConnector(fail_times=1)
    sleeps: list[float] = []

    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=connector,
        retry_attempts=2,
        sleep_fn=sleeps.append,
    )

    assert run.status == SyncRunStatus.COMPLETED.value
    assert connector.calls == 2
    assert sleeps == [test_settings.sync_retry_backoff_seconds]

    runs = RegistrySyncRepository(db_session).list_recent_runs(registry_code="clinicaltrials_gov")
    assert len(runs) == 2


def test_run_registry_sync_exhausts_retries_and_reports_failure(
    db_session: Session, test_settings: Settings
) -> None:
    connector = FakeClinicalTrialsConnector(fail_times=10)
    sleeps: list[float] = []

    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=connector,
        retry_attempts=3,
        sleep_fn=sleeps.append,
    )

    assert run.status == SyncRunStatus.FAILED.value
    assert connector.calls == 4
    backoff = test_settings.sync_retry_backoff_seconds
    assert sleeps == [backoff, backoff * 2, backoff * 4]

    runs = RegistrySyncRepository(db_session).list_recent_runs(registry_code="clinicaltrials_gov")
    assert len(runs) == 4


def test_run_registry_sync_records_unsupported_registry_without_raising(
    db_session: Session, test_settings: Settings
) -> None:
    sleeps: list[float] = []
    run = run_registry_sync(
        db_session,
        "ctri",
        settings=test_settings,
        connector=UnsupportedRegistryConnector(),
        retry_attempts=2,
        sleep_fn=sleeps.append,
    )

    assert run.status == SyncRunStatus.FAILED.value
    assert "does not expose an authorised automated" in (run.error_message or "")
    assert sleeps == []

    failures = RegistrySyncRepository(db_session).list_recent_failures(registry_code="ctri")
    assert len(failures) == 1
    assert failures[0].error_type == "RegistryIntegrationPending"


def test_run_registry_sync_closes_owned_connector(
    db_session: Session, test_settings: Settings, monkeypatch
) -> None:
    connector = FakeClinicalTrialsConnector()
    monkeypatch.setattr(sync_service, "build_connector", lambda code, settings: connector)

    run_registry_sync(db_session, "clinicaltrials_gov", settings=test_settings, retry_attempts=0)
    assert connector.closed is True


def test_get_sync_status_reports_registries_capabilities_and_watermarks(
    db_session: Session, test_settings: Settings
) -> None:
    run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=FakeClinicalTrialsConnector(),
        retry_attempts=0,
    )

    status = get_sync_status(db_session, settings=test_settings)
    assert status.scheduler_enabled == test_settings.sync_scheduler_enabled
    assert status.scheduler_timezone == test_settings.sync_scheduler_timezone

    registry_by_code = {entry.code: entry for entry in status.registries}
    assert {"clinicaltrials_gov", "ctri"}.issubset(registry_by_code)
    clinicaltrials = registry_by_code["clinicaltrials_gov"]
    assert "SEARCH_STUDIES" in clinicaltrials.capabilities
    assert clinicaltrials.trial_count == 1
    assert clinicaltrials.latest_run is not None
    assert clinicaltrials.latest_run.status == SyncRunStatus.COMPLETED.value

    ctri = registry_by_code["ctri"]
    assert ctri.unsupported_operations


def test_get_sync_history_and_errors_report_failures(
    db_session: Session, test_settings: Settings
) -> None:
    run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=FakeClinicalTrialsConnector(fail_times=5),
        retry_attempts=0,
    )

    history = get_sync_history(db_session, registry_code="clinicaltrials_gov")
    assert history.total == 1
    assert history.runs[0].status == SyncRunStatus.FAILED.value

    errors = get_sync_errors(db_session, registry_code="clinicaltrials_gov")
    assert errors.total == 1
    assert errors.errors[0].stage == "fetch"
    assert errors.errors[0].registry_code == "clinicaltrials_gov"


def test_notify_if_failed_posts_alert_when_webhook_configured(
    db_session: Session, monkeypatch
) -> None:
    calls: list[tuple[str, dict]] = []
    monkeypatch.setattr("httpx.post", lambda url, **kwargs: calls.append((url, kwargs)))

    settings = Settings(
        app_env="test",
        database_url="sqlite:///:memory:",
        admin_api_key="k",
        sync_alert_webhook_url="https://hooks.example/alert",
        sync_retry_attempts=0,
    )
    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=settings,
        connector=FakeClinicalTrialsConnector(fail_times=1),
        retry_attempts=0,
    )
    notify_if_failed(run, settings)

    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://hooks.example/alert"
    assert kwargs["json"]["registry_code"] == "clinicaltrials_gov"


def test_notify_if_failed_is_noop_when_no_webhook(
    db_session: Session, test_settings: Settings
) -> None:
    run = run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=test_settings,
        connector=FakeClinicalTrialsConnector(),
        retry_attempts=0,
    )
    # A successful run never alerts; this must not raise regardless of webhook config.
    notify_if_failed(run, test_settings)
