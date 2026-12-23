"""Dedicated single-process background sync worker entrypoint (Phase 19).

Persists multi-worker heartbeats to the shared database so separate Render API
instances can observe worker health accurately without shared local filesystems.
"""

from __future__ import annotations

import logging
import os
import signal
import socket
import sys
import threading
from uuid import uuid4

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging
from app.services.distributed_ops_service import DistributedWorkerService
from app.services.sync_scheduler import SyncScheduler

logger = logging.getLogger(__name__)


def _emit_db_heartbeat(*, worker_id: str, version: str, scheduler_running: bool) -> None:
    session = get_session_factory()()
    try:
        DistributedWorkerService(session).upsert_heartbeat(
            worker_id=worker_id,
            worker_version=version,
            scheduler_running=scheduler_running,
        )
    except Exception as exc:
        logger.warning("Worker heartbeat DB update failed error=%s", type(exc).__name__)
    finally:
        session.close()


def main() -> int:
    settings = get_settings()
    configure_logging(
        settings.log_level,
        service="trialbridge-sync-worker",
        environment=settings.app_env,
        json_format=settings.log_json_format,
    )

    if not settings.sync_scheduler_enabled:
        logger.warning(
            "Dedicated sync worker started with SYNC_SCHEDULER_ENABLED=false; exiting cleanly."
        )
        return 0

    worker_id = (
        os.environ.get("RENDER_INSTANCE_ID")
        or f"{socket.gethostname()}-{uuid4().hex[:8]}"
    )
    stop_event = threading.Event()

    def _handle_signal(signum: int, _frame: object) -> None:
        logger.info("Received signal %s; shutting down sync worker.", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    scheduler = SyncScheduler(settings)
    scheduler.start()
    logger.info("TrialBridge dedicated sync worker running (worker_id=%s).", worker_id)
    try:
        while not stop_event.is_set():
            _emit_db_heartbeat(
                worker_id=worker_id,
                version=settings.app_version,
                scheduler_running=scheduler.running,
            )
            stop_event.wait(timeout=30.0)
    finally:
        _emit_db_heartbeat(
            worker_id=worker_id,
            version=settings.app_version,
            scheduler_running=False,
        )
        scheduler.shutdown()
        logger.info("TrialBridge dedicated sync worker stopped (worker_id=%s).", worker_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
