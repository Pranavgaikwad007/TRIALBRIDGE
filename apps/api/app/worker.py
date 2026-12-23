"""Dedicated single-process background sync worker entrypoint (Phase 15).

Run with:
    python -m app.worker

Keep ``SYNC_SCHEDULER_ENABLED=false`` on all API web workers so scheduled
registry synchronizations never execute twice.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.services.operations_service import write_worker_heartbeat
from app.services.sync_scheduler import SyncScheduler

logger = logging.getLogger(__name__)


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)

    if not settings.sync_scheduler_enabled:
        logger.warning(
            "Dedicated sync worker started with SYNC_SCHEDULER_ENABLED=false; exiting cleanly."
        )
        return 0

    stop_event = threading.Event()

    def _handle_signal(signum: int, _frame: object) -> None:
        logger.info("Received signal %s; shutting down sync worker.", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    scheduler = SyncScheduler(settings)
    scheduler.start()
    logger.info("TrialBridge dedicated sync worker running.")
    try:
        while not stop_event.is_set():
            write_worker_heartbeat(scheduler_running=scheduler.running)
            stop_event.wait(timeout=30.0)
    finally:
        write_worker_heartbeat(scheduler_running=False)
        scheduler.shutdown()
        logger.info("TrialBridge dedicated sync worker stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
