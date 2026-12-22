"""Tests for the background synchronization scheduler."""

from __future__ import annotations

from types import SimpleNamespace

from app.core.config import Settings
from app.models.enums import SyncTrigger
from app.services import sync_scheduler
from app.services.sync_scheduler import SyncScheduler, run_scheduled_sync
from sqlalchemy.orm import Session


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "app_env": "test",
        "database_url": "sqlite:///:memory:",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def test_scheduler_does_not_start_when_disabled() -> None:
    scheduler = SyncScheduler(_settings(sync_scheduler_enabled=False))
    scheduler.start()
    assert scheduler.running is False
    scheduler.shutdown()


def test_scheduler_does_not_start_without_schedules() -> None:
    scheduler = SyncScheduler(
        _settings(sync_scheduler_enabled=True, sync_registry_schedules={})
    )
    scheduler.start()
    assert scheduler.running is False


def test_scheduler_registers_registry_cron_jobs() -> None:
    scheduler = SyncScheduler(
        _settings(
            sync_scheduler_enabled=True,
            sync_scheduler_timezone="UTC",
            sync_registry_schedules={"clinicaltrials_gov": "0 3 * * *"},
        )
    )
    try:
        scheduler.start()
        assert scheduler.running is True
        assert scheduler._scheduler is not None
        job_ids = {job.id for job in scheduler._scheduler.get_jobs()}
        assert job_ids == {"sync:clinicaltrials_gov"}
    finally:
        scheduler.shutdown()
    assert scheduler.running is False


def test_scheduler_skips_invalid_cron_expressions() -> None:
    scheduler = SyncScheduler(
        _settings(
            sync_scheduler_enabled=True,
            sync_registry_schedules={
                "clinicaltrials_gov": "not a cron",
                "who_ictrp": "0 4 * * *",
            },
        )
    )
    try:
        scheduler.start()
        assert scheduler.running is True
        assert scheduler._scheduler is not None
        job_ids = {job.id for job in scheduler._scheduler.get_jobs()}
        assert job_ids == {"sync:who_ictrp"}
    finally:
        scheduler.shutdown()


def test_run_scheduled_sync_invokes_service_and_closes_session(
    db_session: Session, monkeypatch
) -> None:
    recorded: dict[str, object] = {}

    def fake_run(session, registry_code, *, settings=None, trigger=None, **kwargs):
        recorded["registry_code"] = registry_code
        recorded["trigger"] = trigger
        return SimpleNamespace(
            id="run-1",
            status="COMPLETED",
            inserted_count=0,
            updated_count=0,
            unchanged_count=0,
            failed_count=0,
            pages_fetched=0,
        )

    monkeypatch.setattr(sync_scheduler.sync_service, "run_registry_sync", fake_run)
    monkeypatch.setattr(sync_scheduler.sync_service, "notify_if_failed", lambda run, settings: None)
    monkeypatch.setattr(sync_scheduler, "get_session_factory", lambda: (lambda: db_session))

    run_id = run_scheduled_sync("clinicaltrials_gov", settings=_settings())

    assert run_id == "run-1"
    assert recorded["registry_code"] == "clinicaltrials_gov"
    assert recorded["trigger"] == SyncTrigger.SCHEDULED


def test_run_scheduled_sync_swallows_unexpected_errors(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise RuntimeError("unexpected")

    class _DummySession:
        def close(self) -> None:
            return None

    monkeypatch.setattr(sync_scheduler.sync_service, "run_registry_sync", boom)
    monkeypatch.setattr(sync_scheduler, "get_session_factory", lambda: (lambda: _DummySession()))

    assert run_scheduled_sync("clinicaltrials_gov", settings=_settings()) == ""
