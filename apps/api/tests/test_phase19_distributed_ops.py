"""Phase 19: Distributed worker heartbeats, persistent incidents, alerts, and job history tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.models.auth import UserAccount
from app.models.enums import UserRole
from app.services.distributed_ops_service import (
    DistributedAlertService,
    DistributedWorkerService,
    PersistentIncidentService,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_multiple_workers_heartbeats_and_job_history(db_session: Session) -> None:
    svc = DistributedWorkerService(db_session)
    svc.upsert_heartbeat(worker_id="worker-a", scheduler_running=True, hostname="host-a")
    svc.upsert_heartbeat(worker_id="worker-b", scheduler_running=False, hostname="host-b")

    workers = {w["worker_id"]: w for w in svc.list_heartbeats()}
    assert set(workers.keys()) == {"worker-a", "worker-b"}
    assert workers["worker-a"]["status"] == "RUNNING"
    assert workers["worker-b"]["status"] == "UNHEALTHY"

    future = datetime.now(UTC) + timedelta(seconds=180)
    delayed = {w["worker_id"]: w for w in svc.list_heartbeats(now=future)}
    assert delayed["worker-a"]["status"] == "DELAYED"

    job = svc.record_job_start(
        job_type="registry_sync", worker_id="worker-a", affected_registry="clinicaltrials_gov"
    )
    svc.record_job_finish(job.job_id, status="SUCCEEDED", duration_ms=142.5)
    jobs = svc.list_recent_jobs(limit=10)
    assert len(jobs) == 1
    assert jobs[0]["status"] == "SUCCEEDED"
    assert jobs[0]["worker_id"] == "worker-a"


def test_distributed_alert_dedup_cooldown_and_recovery(db_session: Session) -> None:
    svc = DistributedAlertService(db_session)
    t0 = datetime.now(UTC)

    assert svc.emit(
        alert_key="db_pool_exhausted",
        severity="SEV-1",
        affected_service="trialbridge-api",
        summary="DB connection pool saturated",
        cooldown_seconds=300,
        now=t0,
    )
    # Suppressed during cooldown; occurrence count still increments.
    assert not svc.emit(
        alert_key="db_pool_exhausted",
        severity="SEV-1",
        affected_service="trialbridge-api",
        summary="DB connection pool saturated",
        cooldown_seconds=300,
        now=t0 + timedelta(seconds=60),
    )
    # Allowed after cooldown expires.
    assert svc.emit(
        alert_key="db_pool_exhausted",
        severity="SEV-1",
        affected_service="trialbridge-api",
        summary="DB connection pool saturated",
        cooldown_seconds=300,
        now=t0 + timedelta(seconds=360),
    )
    alerts = svc.list_alerts(active_only=True)
    assert len(alerts) == 1
    assert alerts[0]["occurrence_count"] == 3

    assert svc.resolve(alert_key="db_pool_exhausted", now=t0 + timedelta(seconds=400)) is True
    assert svc.resolve(alert_key="db_pool_exhausted") is False
    assert svc.list_alerts(active_only=True) == []


def test_persistent_incident_lifecycle_and_admin_endpoints(
    client: TestClient, db_session: Session
) -> None:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": "p19_admin@example.org",
            "password": "Password123!",
            "display_name": "P19 Admin",
            "privacy_policy_accepted": True,
            "terms_accepted": True,
            "medical_data_processing_consent": True,
        },
    )
    assert r.status_code == 201
    user_id = r.json()["user"]["id"]
    tok = r.json()["access_token"]
    acct = db_session.get(UserAccount, user_id)
    assert acct is not None
    acct.role = UserRole.ADMIN.value
    db_session.commit()
    hdrs = {"Authorization": f"Bearer {tok}"}

    # Seed worker + alert directly into shared DB.
    DistributedWorkerService(db_session).upsert_heartbeat(
        worker_id="render-worker-1", scheduler_running=True
    )
    DistributedAlertService(db_session).emit(
        alert_key="sync_delayed",
        severity="SEV-2",
        affected_service="trialbridge-sync-worker",
        summary="Sync delayed",
    )

    overview = client.get("/api/v1/admin/operations/overview", headers=hdrs)
    assert overview.status_code == 200
    body = overview.json()
    assert "metrics" in body
    assert body["shared_metrics"]["worker_count"] == 1
    assert body["shared_metrics"]["active_alerts"] == 1

    workers_resp = client.get("/api/v1/admin/operations/worker-health", headers=hdrs)
    assert len(workers_resp.json()["workers"]) == 1
    assert isinstance(client.get("/api/v1/admin/operations/jobs", headers=hdrs).json(), list)
    assert len(client.get("/api/v1/admin/operations/alerts", headers=hdrs).json()) == 1

    # Persistent incident + immutable events + reopen.
    created = client.post(
        "/api/v1/admin/operations/incidents",
        headers=hdrs,
        json={
            "title": "Worker delayed on staging",
            "severity": "SEV-2",
            "affected_service": "trialbridge-sync-worker",
            "description": "Synthetic drill incident.",
        },
    )
    assert created.status_code == 201
    inc_id = created.json()["incident_id"]

    client.patch(
        f"/api/v1/admin/operations/incidents/{inc_id}",
        headers=hdrs,
        json={"status": "ACKNOWLEDGED"},
    )
    client.patch(
        f"/api/v1/admin/operations/incidents/{inc_id}",
        headers=hdrs,
        json={"status": "RESOLVED", "resolution_notes": "Recovered"},
    )
    reopened = client.patch(
        f"/api/v1/admin/operations/incidents/{inc_id}",
        headers=hdrs,
        json={"status": "OPEN", "resolution_notes": "Reopened for audit"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None

    events = client.get(f"/api/v1/admin/operations/incidents/{inc_id}/events", headers=hdrs).json()
    assert [e["new_status"] for e in events] == ["OPEN", "ACKNOWLEDGED", "RESOLVED", "OPEN"]

    # Confirm service reads directly from persistent table (survives new service instance).
    assert PersistentIncidentService(db_session).active_count() == 1
