"""Phase 18: Observability, redaction, metrics, heartbeat, alerting, and incident tests."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.core.error_tracking import scrub_event
from app.core.logging import (
    JsonLogFormatter,
    correlation_id_var,
    redact_sensitive_text,
    request_id_var,
)
from app.core.metrics import metrics
from app.models.auth import UserAccount
from app.models.enums import UserRole
from app.services.operations_service import (
    AlertingService,
    classify_registry_health,
    incident_store,
    read_worker_heartbeat,
    write_worker_heartbeat,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_json_logging_includes_ids_and_redacts_secrets() -> None:
    req_tok = request_id_var.set("req-123")
    corr_tok = correlation_id_var.set("corr-456")
    try:
        formatter = JsonLogFormatter(service="trialbridge-api", environment="test")
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="auth failed authorization=Bearer secretJWTtoken123 password=myPass! cookie=abc",
            args=(),
            exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert parsed["request_id"] == "req-123"
        assert parsed["correlation_id"] == "corr-456"
        assert "secretJWTtoken123" not in parsed["message"]
        assert "myPass!" not in parsed["message"]
        assert "[REDACTED]" in parsed["message"]
    finally:
        request_id_var.reset(req_tok)
        correlation_id_var.reset(corr_tok)


def test_redact_and_sentry_scrub_remove_sensitive_data() -> None:
    assert "tok123" not in redact_sensitive_text("token=tok123")
    event = {
        "message": "err api_key=SUPERSECRET",
        "request": {
            "data": {"medical_condition": "sensitive"},
            "cookies": {"tb_access": "jwt"},
            "headers": {"Authorization": "Bearer abc", "Accept": "application/json"},
        },
    }
    scrubbed = scrub_event(event)
    assert "SUPERSECRET" not in scrubbed["message"]
    assert "data" not in scrubbed["request"]
    assert "cookies" not in scrubbed["request"]
    assert scrubbed["request"]["headers"]["Authorization"] == "[REDACTED]"
    assert scrubbed["request"]["headers"]["Accept"] == "application/json"


def test_registry_health_classification() -> None:
    now = datetime.now(UTC)
    assert (
        classify_registry_health(
            is_enabled=False,
            integration_status="PENDING_AUTHORIZED_ACCESS",
            last_successful_sync_at=None,
            last_run_status=None,
            now=now,
        )
        == "NOT_CONFIGURED"
    )
    assert (
        classify_registry_health(
            is_enabled=True,
            integration_status="ACTIVE",
            last_successful_sync_at=now - timedelta(hours=2),
            last_run_status="SUCCEEDED",
            now=now,
        )
        == "HEALTHY"
    )
    assert (
        classify_registry_health(
            is_enabled=True,
            integration_status="ACTIVE",
            last_successful_sync_at=now - timedelta(hours=48),
            last_run_status="SUCCEEDED",
            now=now,
        )
        == "DELAYED"
    )
    assert (
        classify_registry_health(
            is_enabled=True,
            integration_status="ACTIVE",
            last_successful_sync_at=now - timedelta(hours=100),
            last_run_status="SUCCEEDED",
            now=now,
        )
        == "STALE"
    )
    assert (
        classify_registry_health(
            is_enabled=True,
            integration_status="ACTIVE",
            last_successful_sync_at=now - timedelta(hours=1),
            last_run_status="FAILED",
            now=now,
        )
        == "FAILED"
    )


def test_worker_heartbeat_states(tmp_path: Path) -> None:
    hb = tmp_path / "hb.json"
    assert read_worker_heartbeat(heartbeat_path=hb)["status"] == "MISSING"

    write_worker_heartbeat(scheduler_running=True, heartbeat_path=hb)
    assert read_worker_heartbeat(heartbeat_path=hb)["status"] == "RUNNING"

    future = datetime.now(UTC) + timedelta(seconds=180)
    assert read_worker_heartbeat(heartbeat_path=hb, now=future)["status"] == "DELAYED"

    later = datetime.now(UTC) + timedelta(seconds=400)
    assert read_worker_heartbeat(heartbeat_path=hb, now=later)["status"] == "UNHEALTHY"

    write_worker_heartbeat(scheduler_running=False, heartbeat_path=hb)
    assert read_worker_heartbeat(heartbeat_path=hb)["status"] == "UNHEALTHY"


def test_alert_deduplication_cooldown_and_recovery() -> None:
    alerts = AlertingService(cooldown_seconds=300)
    assert alerts.emit(
        alert_key="redis_down",
        severity="SEV-1",
        summary="Redis unreachable",
        service="trialbridge-api",
        now_monotonic=100.0,
    )
    # Suppressed during cooldown.
    assert not alerts.emit(
        alert_key="redis_down",
        severity="SEV-1",
        summary="Redis still unreachable",
        service="trialbridge-api",
        now_monotonic=150.0,
    )
    # Allowed after cooldown.
    assert alerts.emit(
        alert_key="redis_down",
        severity="SEV-1",
        summary="Redis still unreachable",
        service="trialbridge-api",
        now_monotonic=450.0,
    )
    assert alerts.resolve(alert_key="redis_down", service="trialbridge-api") is True
    assert alerts.resolve(alert_key="redis_down", service="trialbridge-api") is False


def test_admin_operations_rbac_metrics_and_incident_lifecycle(
    client: TestClient, db_session: Session
) -> None:
    metrics.reset()
    incident_store.reset()

    # Unauthenticated blocked.
    assert client.get("/api/v1/admin/operations/overview").status_code == 401
    assert client.get("/api/v1/admin/operations/metrics").status_code == 401

    # Register regular user -> 403.
    r_user = client.post(
        "/api/v1/auth/register",
        json={
            "email": "obs_patient@example.org",
            "password": "Password123!",
            "display_name": "Obs Patient",
            "privacy_policy_accepted": True,
            "terms_accepted": True,
            "medical_data_processing_consent": True,
        },
    )
    assert r_user.status_code == 201
    tok_user = r_user.json()["access_token"]
    assert (
        client.get(
            "/api/v1/admin/operations/overview",
            headers={"Authorization": f"Bearer {tok_user}"},
        ).status_code
        == 403
    )

    # Promote to ADMIN -> 200.
    user_id = r_user.json()["user"]["id"]
    acct = db_session.get(UserAccount, user_id)
    assert acct is not None
    acct.role = UserRole.ADMIN.value
    db_session.commit()
    hdrs = {"Authorization": f"Bearer {tok_user}", "X-Request-ID": "trace-req-001"}

    overview = client.get("/api/v1/admin/operations/overview", headers=hdrs)
    assert overview.status_code == 200
    assert overview.headers["x-request-id"] == "trace-req-001"
    assert overview.json()["api_status"] == "ok"

    assert client.get("/api/v1/admin/operations/registry-health", headers=hdrs).status_code == 200
    assert client.get("/api/v1/admin/operations/worker-health", headers=hdrs).status_code == 200
    assert client.get("/api/v1/admin/operations/recent-errors", headers=hdrs).status_code == 200

    prom = client.get("/api/v1/admin/operations/metrics", headers=hdrs)
    assert prom.status_code == 200
    assert "trialbridge_http_requests_total" in prom.text

    # Incident lifecycle.
    created = client.post(
        "/api/v1/admin/operations/incidents",
        headers=hdrs,
        json={
            "title": "Simulated sync delay",
            "severity": "SEV-3",
            "affected_service": "trialbridge-sync-worker",
            "description": "Synthetic drill incident.",
        },
    )
    assert created.status_code == 201
    inc_id = created.json()["incident_id"]

    ack = client.patch(
        f"/api/v1/admin/operations/incidents/{inc_id}",
        headers=hdrs,
        json={"status": "ACKNOWLEDGED"},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged_at"] is not None

    resolved = client.patch(
        f"/api/v1/admin/operations/incidents/{inc_id}",
        headers=hdrs,
        json={"status": "RESOLVED", "resolution_notes": "Drill completed."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolved_at"] is not None
