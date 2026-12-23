"""Phase 18: Registry health, worker heartbeat, alerting, and incident management."""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

logger = logging.getLogger(__name__)

RegistryHealthState = Literal["HEALTHY", "DELAYED", "STALE", "FAILED", "NOT_CONFIGURED"]
WorkerHealthState = Literal["RUNNING", "DELAYED", "UNHEALTHY", "MISSING"]
IncidentSeverity = Literal["SEV-1", "SEV-2", "SEV-3", "SEV-4"]
IncidentStatus = Literal["OPEN", "ACKNOWLEDGED", "INVESTIGATING", "MITIGATED", "RESOLVED"]

_HEARTBEAT_FILE = Path(".worker_heartbeat.json")


def classify_registry_health(
    *,
    is_enabled: bool,
    integration_status: str,
    last_successful_sync_at: datetime | None,
    last_run_status: str | None,
    healthy_hours: int = 36,
    delayed_hours: int = 72,
    now: datetime | None = None,
) -> RegistryHealthState:
    """Classify registry sync health (distinct from clinical trial recruitment status)."""
    if not is_enabled or integration_status == "PENDING_AUTHORIZED_ACCESS":
        return "NOT_CONFIGURED"
    if last_run_status == "FAILED":
        return "FAILED"
    if last_successful_sync_at is None:
        return "STALE"
    ref = now or datetime.now(UTC)
    ts = (
        last_successful_sync_at.replace(tzinfo=UTC)
        if last_successful_sync_at.tzinfo is None
        else last_successful_sync_at.astimezone(UTC)
    )
    age_hours = (ref - ts).total_seconds() / 3600.0
    if age_hours <= healthy_hours:
        return "HEALTHY"
    if age_hours <= delayed_hours:
        return "DELAYED"
    return "STALE"


def write_worker_heartbeat(
    *,
    scheduler_running: bool,
    last_job_at: str | None = None,
    last_job_status: str | None = None,
    heartbeat_path: Path = _HEARTBEAT_FILE,
) -> dict[str, Any]:
    """Persist a lightweight worker heartbeat payload (no secrets or PII)."""
    payload: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "scheduler_running": scheduler_running,
        "last_job_at": last_job_at,
        "last_job_status": last_job_status,
    }
    try:
        heartbeat_path.write_text(json.dumps(payload), encoding="utf-8")
    except OSError as exc:
        logger.warning("Failed to persist worker heartbeat error=%s", type(exc).__name__)
    return payload


def read_worker_heartbeat(
    *,
    heartbeat_path: Path = _HEARTBEAT_FILE,
    running_max_seconds: int = 120,
    delayed_max_seconds: int = 300,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Read and classify worker heartbeat state."""
    if not heartbeat_path.exists():
        return {"status": "MISSING", "heartbeat": None, "age_seconds": None}
    try:
        data = json.loads(heartbeat_path.read_text(encoding="utf-8"))
        ts = datetime.fromisoformat(data["timestamp"])
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        age = ((now or datetime.now(UTC)) - ts).total_seconds()
        if not data.get("scheduler_running", False):
            state: WorkerHealthState = "UNHEALTHY"
        elif age <= running_max_seconds:
            state = "RUNNING"
        elif age <= delayed_max_seconds:
            state = "DELAYED"
        else:
            state = "UNHEALTHY"
        return {"status": state, "heartbeat": data, "age_seconds": round(age, 1)}
    except Exception:
        return {"status": "UNHEALTHY", "heartbeat": None, "age_seconds": None}


class AlertingService:
    """Deduplicated operational alerting with cooldown and recovery notifications."""

    def __init__(self, *, cooldown_seconds: int = 300) -> None:
        self._cooldown_seconds = cooldown_seconds
        self._lock = threading.Lock()
        self._last_sent: dict[str, float] = {}
        self._active_alerts: set[str] = set()
        self.history: list[dict[str, Any]] = []

    def emit(
        self,
        *,
        alert_key: str,
        severity: IncidentSeverity,
        summary: str,
        service: str,
        now_monotonic: float | None = None,
    ) -> bool:
        """Emit an operational alert unless suppressed by cooldown. No PII allowed."""
        now = time.monotonic() if now_monotonic is None else now_monotonic
        with self._lock:
            prev = self._last_sent.get(alert_key)
            if prev is not None and (now - prev) < self._cooldown_seconds:
                return False
            self._last_sent[alert_key] = now
            self._active_alerts.add(alert_key)
            entry = {
                "type": "ALERT",
                "alert_key": alert_key,
                "severity": severity,
                "service": service,
                "summary": summary[:300],
                "timestamp": datetime.now(UTC).isoformat(),
            }
            self.history.append(entry)
        logger.warning(
            "Operational alert emitted key=%s severity=%s service=%s",
            alert_key,
            severity,
            service,
        )
        return True

    def resolve(self, *, alert_key: str, service: str) -> bool:
        """Emit a recovery notification if the alert was active."""
        with self._lock:
            if alert_key not in self._active_alerts:
                return False
            self._active_alerts.discard(alert_key)
            self._last_sent.pop(alert_key, None)
            entry = {
                "type": "RECOVERY",
                "alert_key": alert_key,
                "service": service,
                "summary": f"{alert_key} recovered",
                "timestamp": datetime.now(UTC).isoformat(),
            }
            self.history.append(entry)
        logger.info("Operational alert resolved key=%s service=%s", alert_key, service)
        return True


@dataclass
class OperationalIncident:
    incident_id: str
    title: str
    severity: IncidentSeverity
    affected_service: str
    description: str
    status: IncidentStatus = "OPEN"
    assigned_operator: str | None = None
    resolution_notes: str | None = None
    detected_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    acknowledged_at: str | None = None
    resolved_at: str | None = None


class IncidentStore:
    """In-memory incident lifecycle store (separate from patient medical records)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[str, OperationalIncident] = {}

    def create(
        self,
        *,
        title: str,
        severity: IncidentSeverity,
        affected_service: str,
        description: str,
        assigned_operator: str | None = None,
    ) -> dict[str, Any]:
        inc_id = f"INC-{uuid4().hex[:8].upper()}"
        inc = OperationalIncident(
            incident_id=inc_id,
            title=title.strip()[:200],
            severity=severity,
            affected_service=affected_service.strip()[:100],
            description=description.strip()[:2000],
            assigned_operator=assigned_operator,
        )
        with self._lock:
            self._items[inc_id] = inc
        return asdict(inc)

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(item) for item in reversed(list(self._items.values()))]

    def update(
        self,
        incident_id: str,
        *,
        status: IncidentStatus | None = None,
        assigned_operator: str | None = None,
        resolution_notes: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            inc = self._items.get(incident_id)
            if inc is None:
                return None
            if status is not None:
                inc.status = status
                now_iso = datetime.now(UTC).isoformat()
                if status == "ACKNOWLEDGED" and inc.acknowledged_at is None:
                    inc.acknowledged_at = now_iso
                if status == "RESOLVED" and inc.resolved_at is None:
                    inc.resolved_at = now_iso
            if assigned_operator is not None:
                inc.assigned_operator = assigned_operator
            if resolution_notes is not None:
                inc.resolution_notes = resolution_notes[:2000]
            return asdict(inc)

    def reset(self) -> None:
        with self._lock:
            self._items.clear()


alerting_service = AlertingService()
incident_store = IncidentStore()
