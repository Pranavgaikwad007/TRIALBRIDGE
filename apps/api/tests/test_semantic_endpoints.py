"""Tests for the semantic search API and administrative semantic endpoints."""

from __future__ import annotations

from app.core.config import get_settings
from app.main import app
from app.models.enums import SyncTrigger
from app.services.semantic_index_service import SemanticIndexService
from fastapi.testclient import TestClient

from tests.fixtures.semantic import make_trial

ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}


def _index(session, settings, trials) -> None:
    SemanticIndexService.from_settings(session, settings).run_index(
        trials=list(trials), trigger=SyncTrigger.MANUAL, prune=False
    )


def _seed(session):
    diabetes = make_trial(
        session,
        registry_id="NCT00000001",
        official_title="Phase 3 Study of Compound X in Type 2 Diabetes Mellitus",
        brief_summary="Evaluates a glucose-lowering therapy in diabetes.",
        conditions=["Type 2 Diabetes Mellitus"],
        keywords=["diabetes", "glucose"],
        eligibility_criteria_raw="Inclusion: adults with diabetes.",
        study_phase="PHASE3",
        recruitment_status="RECRUITING",
        locations=[("Mumbai", "India")],
    )
    oncology = make_trial(
        session,
        registry_id="NCT00000002",
        official_title="Study of Compound Y in Metastatic Breast Neoplasms",
        brief_summary="Evaluates an oncology regimen.",
        conditions=["Breast Neoplasms"],
        study_phase="PHASE2",
        recruitment_status="COMPLETED",
        locations=[("Boston", "United States")],
    )
    return diabetes, oncology


def test_semantic_search_requires_query(client: TestClient) -> None:
    assert client.get("/api/v1/search/semantic").status_code == 422
    assert client.get("/api/v1/search/semantic", params={"q": ""}).status_code == 422


def test_semantic_search_validates_limit(client: TestClient) -> None:
    too_small = client.get("/api/v1/search/semantic", params={"q": "diabetes", "limit": 0})
    assert too_small.status_code == 422
    assert (
        client.get("/api/v1/search/semantic", params={"q": "diabetes", "limit": 9999}).status_code
        == 422
    )


def test_semantic_search_validates_status_filter(client: TestClient) -> None:
    response = client.get(
        "/api/v1/search/semantic", params={"q": "diabetes", "status": "NOT_A_STATUS"}
    )
    assert response.status_code == 422


def test_semantic_search_returns_structured_results(
    client: TestClient, db_session, test_settings
) -> None:
    diabetes, _ = _seed(db_session)
    _index(db_session, test_settings, [diabetes])

    response = client.get("/api/v1/search/semantic", params={"q": "type 2 diabetes"})
    assert response.status_code == 200

    body = response.json()
    assert body["query"] == "type 2 diabetes"
    assert body["total"] >= 1
    assert "similarity" in body["similarity_notice"].lower()

    top = body["results"][0]
    assert top["trial_id"] == diabetes.id
    assert top["registry_id"] == "NCT00000001"
    assert top["registry_source"] == "clinicaltrials_gov"
    assert top["title"].startswith("Phase 3 Study")
    assert top["conditions"] == ["Type 2 Diabetes Mellitus"]
    assert top["recruitment_status"] == "RECRUITING"
    assert top["study_phase"] == "PHASE3"
    assert top["locations"] == ["Mumbai, India"]
    assert top["source_url"].endswith("NCT00000001")
    assert top["registry_last_updated_date"] == "2026-12-01"
    assert isinstance(top["similarity_score"], float)


def test_semantic_search_hides_internal_embedding_details(
    client: TestClient, db_session, test_settings
) -> None:
    diabetes, _ = _seed(db_session)
    _index(db_session, test_settings, [diabetes])

    body = client.get("/api/v1/search/semantic", params={"q": "diabetes"}).json()
    for hidden in ("embedding", "content_hash", "document_id", "document_variant"):
        assert hidden not in body["results"][0]


def test_semantic_search_honours_limit(client: TestClient, db_session, test_settings) -> None:
    diabetes, oncology = _seed(db_session)
    _index(db_session, test_settings, [diabetes, oncology])

    body = client.get("/api/v1/search/semantic", params={"q": "study", "limit": 1}).json()
    assert body["limit"] == 1
    assert len(body["results"]) <= 1


def test_semantic_search_applies_metadata_filters(
    client: TestClient, db_session, test_settings
) -> None:
    diabetes, oncology = _seed(db_session)
    _index(db_session, test_settings, [diabetes, oncology])

    body = client.get(
        "/api/v1/search/semantic", params={"q": "study", "status": "COMPLETED"}
    ).json()
    assert [result["trial_id"] for result in body["results"]] == [oncology.id]
    assert body["applied_filters"]["recruitment_status"] == "COMPLETED"


def test_semantic_search_returns_503_when_disabled(client: TestClient, test_settings) -> None:
    disabled = test_settings.model_copy(update={"semantic_search_enabled": False})
    app.dependency_overrides[get_settings] = lambda: disabled
    response = client.get("/api/v1/search/semantic", params={"q": "diabetes"})
    assert response.status_code == 503


def test_admin_semantic_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/admin/semantic/status").status_code == 401
    assert client.post("/api/v1/admin/semantic/reindex", json={}).status_code == 401


def test_admin_semantic_status_reports_configuration(
    client: TestClient, db_session, test_settings
) -> None:
    diabetes, _ = _seed(db_session)
    _index(db_session, test_settings, [diabetes])

    response = client.get("/api/v1/admin/semantic/status", headers=ADMIN_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["embedding_dimension"] > 0
    assert body["indexed_documents"] == 3
    assert body["records_by_status"]["INDEXED"] == 3


def test_admin_semantic_reindex_runs_and_reports(client: TestClient, db_session) -> None:
    _seed(db_session)
    response = client.post(
        "/api/v1/admin/semantic/reindex", json={"rebuild": True}, headers=ADMIN_HEADERS
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["trigger"] == "MANUAL"
    assert body["indexed_count"] == 5
    assert body["embedding_dimension"] > 0


def test_semantic_routes_are_registered(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/search/semantic" in paths
    assert "/api/v1/admin/semantic/reindex" in paths
    assert "/api/v1/admin/semantic/status" in paths
