"""Background synchronization scheduler built on APScheduler.

The scheduler is intentionally lightweight: it keeps cron jobs in memory and
runs the same :func:`app.services.sync_service.run_registry_sync` orchestration
used by the admin API and CLI. No external broker or worker infrastructure is
required, which keeps operational complexity low while still delivering
per-registry schedules, retries, execution logs, and failure alerts.

Scheduling is configurable purely through environment variables
(``SYNC_SCHEDULER_ENABLED``, ``SYNC_SCHEDULER_TIMEZONE``,
``SYNC_REGISTRY_SCHEDULES``).
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.models.enums import SyncTrigger
from app.services import sync_service

logger = logging.getLogger(__name__)


def run_scheduled_sync(registry_code: str, *, settings: Settings | None = None) -> str:
    """Execute one scheduled synchronization for a registry.

    Opens a short-lived session so background work never shares a request-scoped
    session. Unexpected errors are logged and swallowed so a single failing
    registry cannot crash the scheduler thread.
    """
    settings = settings or get_settings()
    session = get_session_factory()()
    try:
        logger.info("Scheduled sync starting for registry %s", registry_code)
        run = sync_service.run_registry_sync(
            session,
            registry_code,
            settings=settings,
            trigger=SyncTrigger.SCHEDULED,
        )
        sync_service.notify_if_failed(run, settings)
        logger.info(
            "Scheduled sync for %s finished (status=%s inserted=%d updated=%d unchanged=%d "
            "failed=%d pages=%d)",
            registry_code,
            run.status,
            run.inserted_count,
            run.updated_count,
            run.unchanged_count,
            run.failed_count,
            run.pages_fetched,
        )
        return run.id
    except Exception:  # pragma: no cover - defensive: keep the scheduler alive
        logger.exception("Scheduled sync for %s raised an unexpected error", registry_code)
        return ""
    finally:
        session.close()


class SyncScheduler:
    """Owns the APScheduler instance and the per-registry cron jobs."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._scheduler: BackgroundScheduler | None = None

    @property
    def running(self) -> bool:
        return self._scheduler is not None and self._scheduler.running

    def start(self) -> None:
        """Start the scheduler and register jobs, if enabled and configured."""
        if not self.settings.sync_scheduler_enabled:
            logger.info("Sync scheduler disabled (SYNC_SCHEDULER_ENABLED=false).")
            return

        schedules = self.settings.sync_registry_schedules
        if not schedules:
            logger.warning("Sync scheduler enabled but no registry schedules are configured.")
            return

        scheduler = BackgroundScheduler(timezone=self.settings.sync_scheduler_timezone)
        registered = 0
        for registry_code, cron in schedules.items():
            try:
                trigger = CronTrigger.from_crontab(
                    cron, timezone=self.settings.sync_scheduler_timezone
                )
            except ValueError:
                logger.error(
                    "Invalid cron expression %r for registry %s; skipping this schedule.",
                    cron,
                    registry_code,
                )
                continue
            scheduler.add_job(
                run_scheduled_sync,
                trigger=trigger,
                args=(registry_code,),
                id=f"sync:{registry_code}",
                name=f"Synchronize {registry_code}",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )
            logger.info("Registered sync schedule for %s: %r", registry_code, cron)
            registered += 1

        if registered == 0:
            logger.warning("No valid registry schedules registered; scheduler not started.")
            return

        scheduler.start()
        self._scheduler = scheduler
        logger.info(
            "Sync scheduler started with %d job(s) (timezone=%s).",
            registered,
            self.settings.sync_scheduler_timezone,
        )

    def shutdown(self) -> None:
        """Stop the scheduler if it is running."""
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None
            logger.info("Sync scheduler stopped.")


__all__ = ["SyncScheduler", "run_scheduled_sync"]
