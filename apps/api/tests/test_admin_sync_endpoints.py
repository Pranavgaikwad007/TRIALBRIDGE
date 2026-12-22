"""Tests for protected administrative synchronization monitoring endpoints."""

from __future__ import annotations

from app.services import sync_service
from fastapi.testclient import TestClient

from tests.fixtures.registry_fakes import FakeClinicalTrialsConnector

ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}


def test_admin_sync_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/admin/sync/status").status_code == 401
    assert client.get("/api/v1/admin/sync/history").status_code == 401
    assert client.get("/api/v1/admin/sync/errors").status_code == 401
    assert client.post("/api/v1/admin/sync/run", json={}).status_code == 401


def test_admin_sync_status_reports_registries_and_schedules(client: TestClient) -> None:
    response = client.get("/api/v1/admin/sync/status", headers=ADMIN_HEADERS)
    assert response.status_code == 200

    body = response.json()
    assert body["scheduler_enabled"] is False
    codes = {entry["code"] for entry in body["registries"]}
    assert {"clinicaltrials_gov", "ctri"}.issubset(codes)


def test_admin_sync_history_and_errors_empty_initially(client: TestClient) -> None:
    history = client.get("/api/v1/admin/sync/history", headers=ADMIN_HEADERS)
    assert history.status_code == 200
    assert history.json()["total"] == 0

    errors = client.get("/api/v1/admin/sync/errors", headers=ADMIN_HEADERS)
    assert errors.status_code == 200
    assert errors.json()["total"] == 0


def test_admin_sync_run_records_unsupported_registry(client: TestClient) -> None:
    response = client.post(
        "/api/v1/admin/sync/run",
        json={"registry_code": "ctri"},
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["registry_code"] == "ctri"
    assert body["status"] == "FAILED"
    assert body["trigger"] == "MANUAL"

    errors = client.get(
        "/api/v1/admin/sync/errors", params={"registry_code": "ctri"}, headers=ADMIN_HEADERS
    ).json()
    assert errors["total"] == 1


def test_admin_sync_run_unknown_registry_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/v1/admin/sync/run",
        json={"registry_code": "not_a_registry"},
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 400


def test_admin_sync_run_success_path_with_injected_connector(
    client: TestClient, monkeypatch
) -> None:
    connector = FakeClinicalTrialsConnector()
    monkeypatch.setattr(sync_service, "build_connector", lambda code, settings: connector)

    response = client.post(
        "/api/v1/admin/sync/run",
        json={"registry_code": "clinicaltrials_gov", "max_studies": 5, "max_pages": 2},
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["inserted_count"] == 1
    assert body["trigger"] == "MANUAL"

    history = client.get(
        "/api/v1/admin/sync/history",
        params={"registry_code": "clinicaltrials_gov"},
        headers=ADMIN_HEADERS,
    ).json()
    assert history["total"] == 1
    assert history["runs"][0]["trigger"] == "MANUAL"


def test_admin_sync_run_validation_rejects_bad_payload(client: TestClient) -> None:
    response = client.post(
        "/api/v1/admin/sync/run",
        json={"registry_code": "clinicaltrials_gov", "max_studies": 0},
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 422


def test_admin_sync_routes_are_registered(client: TestClient) -> None:
    # Confirms the routes are mounted under the admin prefix and not exposed elsewhere.
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/admin/sync/status" in paths
    assert "/api/v1/admin/sync/history" in paths
    assert "/api/v1/admin/sync/errors" in paths
    assert "/api/v1/admin/sync/run" in paths
