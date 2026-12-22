"""Repository for registry source metadata, sync runs, and failure logs."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.enums import (
    RegistryCode,
    RegistryIntegrationStatus,
    SyncRunStatus,
    SyncTrigger,
)
from app.models.registry_sync import RegistrySource, SyncFailure, SyncRun

DEFAULT_REGISTRIES: tuple[dict[str, Any], ...] = (
    {
        "code": RegistryCode.CLINICALTRIALS_GOV.value,
        "display_name": "ClinicalTrials.gov",
        "base_url": "https://clinicaltrials.gov/api/v2",
        "integration_status": RegistryIntegrationStatus.ACTIVE.value,
        "is_enabled": True,
        "notes": "Official REST API v2 integration (public clinical trial records).",
    },
    {
        "code": RegistryCode.CTRI.value,
        "display_name": "Clinical Trials Registry - India (CTRI)",
        "base_url": "https://ctri.nic.in/",
        "integration_status": RegistryIntegrationStatus.PENDING_AUTHORIZED_ACCESS.value,
        "is_enabled": False,
        "notes": (
            "Pending authorised structured-data or API access from ICMR-NIMS. "
            "No scraping or CAPTCHA bypassing is performed. See docs/ctri-integration.md."
        ),
    },
)


class RegistrySyncRepository:
    """Manages registry source watermarks, sync run lifecycle, and failure records."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def ensure_default_registries(self) -> list[RegistrySource]:
        """Seed metadata rows for known registries if absent."""
        sources: list[RegistrySource] = []
        for entry in DEFAULT_REGISTRIES:
            existing = self.session.get(RegistrySource, entry["code"])
            if existing is None:
                existing = RegistrySource(**entry)
                self.session.add(existing)
            sources.append(existing)
        self.session.flush()
        return sources

    def list_registries(self) -> list[RegistrySource]:
        self.ensure_default_registries()
        stmt = select(RegistrySource).order_by(RegistrySource.code.asc())
        return list(self.session.execute(stmt).scalars().all())

    def get_latest_run(self, registry_code: str) -> SyncRun | None:
        stmt = (
            select(SyncRun)
            .where(SyncRun.registry_code == registry_code)
            .order_by(SyncRun.started_at.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def start_run(
        self,
        registry_code: str,
        query_params: dict[str, Any],
        *,
        trigger: SyncTrigger = SyncTrigger.MANUAL,
    ) -> SyncRun:
        self.ensure_default_registries()
        now = utc_now()
        source = self.session.get(RegistrySource, registry_code)
        if source is not None:
            source.last_sync_attempt_at = now
        run = SyncRun(
            registry_code=registry_code,
            status=SyncRunStatus.RUNNING.value,
            trigger=trigger.value,
            query_params=query_params,
            started_at=now,
        )
        self.session.add(run)
        self.session.flush()
        return run

    def list_recent_runs(
        self, *, registry_code: str | None = None, limit: int = 20
    ) -> list[SyncRun]:
        """Return the most recent synchronization runs, optionally per registry."""
        stmt = select(SyncRun).order_by(SyncRun.started_at.desc()).limit(limit)
        if registry_code:
            stmt = stmt.where(SyncRun.registry_code == registry_code)
        return list(self.session.execute(stmt).scalars().all())

    def list_recent_failures(
        self, *, registry_code: str | None = None, limit: int = 50
    ) -> list[SyncFailure]:
        """Return the most recent sync failures, optionally filtered by registry."""
        stmt = (
            select(SyncFailure)
            .options(selectinload(SyncFailure.sync_run))
            .order_by(SyncFailure.occurred_at.desc())
            .limit(limit)
        )
        if registry_code:
            stmt = stmt.join(SyncRun).where(SyncRun.registry_code == registry_code)
        return list(self.session.execute(stmt).scalars().all())

    def record_failure(
        self,
        sync_run_id: str,
        *,
        registry_id: str | None,
        stage: str,
        error_type: str,
        error_message: str,
        raw_excerpt: dict[str, Any] | None = None,
    ) -> SyncFailure:
        failure = SyncFailure(
            sync_run_id=sync_run_id,
            registry_id=registry_id,
            stage=stage,
            error_type=error_type,
            error_message=error_message[:2000],
            raw_excerpt=raw_excerpt,
            occurred_at=utc_now(),
        )
        self.session.add(failure)
        self.session.flush()
        return failure

    def complete_run(
        self,
        run: SyncRun,
        *,
        status: SyncRunStatus,
        error_message: str | None = None,
    ) -> SyncRun:
        now = utc_now()
        run.status = status.value
        run.completed_at = now
        run.error_message = error_message[:2000] if error_message else None

        source = self.session.get(RegistrySource, run.registry_code)
        if source is not None:
            if status in (SyncRunStatus.COMPLETED, SyncRunStatus.COMPLETED_WITH_ERRORS):
                source.last_successful_sync_at = now
                source.last_error_message = error_message[:2000] if error_message else None
            else:
                source.last_error_message = error_message[:2000] if error_message else None
        self.session.flush()
        return run
