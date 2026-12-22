"""Integration tests for TrialBridge FastAPI endpoints."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from app.api.deps import get_clinicaltrials_connector
from app.core.config import Settings, get_settings
from app.integrations.registries.base import RegistrySearchPage, RegistrySearchParams
from app.main import app
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.services.normalizer import normalize_clinicaltrials_gov_study
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, SAMPLE_STUDY_2, clone_study


class StubConnector:
    registry_code = "clinicaltrials_gov"
    display_name = "ClinicalTrials.gov"
    base_url = "https://clinicaltrials.gov/api/v2"

    def iter_studies(
        self,
        _params: RegistrySearchParams,
        *,
        max_studies: int | None = None,
        max_pages: int | None = None,
    ) -> Generator[RegistrySearchPage, None, None]:
        yield RegistrySearchPage(studies=[clone_study(SAMPLE_STUDY_1), clone_study(SAMPLE_STUDY_2)])

    def close(self) -> None:
        return None


def _seed_trials(db_session: Session) -> None:
    RegistrySyncRepository(db_session).ensure_default_registries()
    repo = TrialRepository(db_session)
    repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1)))
    repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_2)))
    db_session.commit()


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


def test_list_search_and_detail_endpoints(client: TestClient, db_session: Session) -> None:
    _seed_trials(db_session)

    list_resp = client.get("/api/v1/trials?page=1&page_size=10")
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2

    recruiting_resp = client.get("/api/v1/trials?status=RECRUITING")
    assert recruiting_resp.status_code == 200
    assert recruiting_resp.json()["total"] == 1
    assert recruiting_resp.json()["items"][0]["registry_id"] == "NCT00000001"

    country_resp = client.get("/api/v1/trials?country=United+States")
    assert country_resp.status_code == 200
    assert country_resp.json()["total"] == 1

    search_resp = client.get("/api/v1/trials/search?q=Pune")
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1
    assert search_resp.json()["items"][0]["registry_id"] == "NCT00000002"

    detail_resp = client.get("/api/v1/trials/NCT00000001")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["registry_id"] == "NCT00000001"
    assert len(detail["inclusion_criteria"]) == 2
    assert len(detail["locations"]) == 2
    assert all(loc["hospital_availability_status"] == "UNVERIFIED" for loc in detail["locations"])
    assert len(detail["status_history"]) == 1

    not_found_resp = client.get("/api/v1/trials/NCT99999999")
    assert not_found_resp.status_code == 404


def test_registries_status_endpoint(client: TestClient, db_session: Session) -> None:
    _seed_trials(db_session)
    response = client.get("/api/v1/registries/status")
    assert response.status_code == 200
    codes = {item["code"]: item for item in response.json()}
    assert "clinicaltrials_gov" in codes
    assert "ctri" in codes
    assert codes["clinicaltrials_gov"]["trial_count"] == 2
    assert codes["clinicaltrials_gov"]["integration_status"] == "ACTIVE"
    assert codes["ctri"]["integration_status"] == "PENDING_AUTHORIZED_ACCESS"
    assert codes["ctri"]["is_enabled"] is False


def test_admin_sync_requires_api_key_and_runs_when_authorized(client: TestClient) -> None:
    app.dependency_overrides[get_clinicaltrials_connector] = lambda: StubConnector()

    # Missing key -> 401
    unauth = client.post("/api/v1/admin/sync/clinicaltrials", json={"condition": "diabetes"})
    assert unauth.status_code == 401

    # Wrong key -> 401
    wrong = client.post(
        "/api/v1/admin/sync/clinicaltrials",
        json={"condition": "diabetes"},
        headers={"X-Admin-API-Key": "wrong-key"},
    )
    assert wrong.status_code == 401

    # Valid key -> 200
    ok = client.post(
        "/api/v1/admin/sync/clinicaltrials",
        json={"condition": "diabetes", "max_studies": 10},
        headers={"X-Admin-API-Key": "test-secret-admin-key"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "COMPLETED"
    assert body["inserted_count"] == 2


def test_admin_sync_fails_closed_when_key_missing_and_not_dev_open(client: TestClient) -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        database_url="sqlite:///:memory:",
        admin_api_key=None,
        admin_allow_dev_open=True,
    )
    response = client.post("/api/v1/admin/sync/clinicaltrials", json={"condition": "cancer"})
    assert response.status_code == 503
