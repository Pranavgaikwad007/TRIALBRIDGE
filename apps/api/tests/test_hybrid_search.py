"""Tests for hybrid (BM25 + semantic) retrieval: RRF fusion, ranking signals,
graceful degradation, and the public/admin hybrid endpoints.

All records are synthetic fixtures and never represent real clinical trials.
Retrieval components are stubbed so RRF/ranking behaviour is deterministic.
"""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.main import app
from app.models.enums import SyncTrigger
from app.models.trial import Trial
from app.services.bm25_index_service import BM25ConfigError, BM25SearchHit
from app.services.hybrid_search_service import (
    HybridSearchConfigError,
    HybridSearchFilters,
    HybridSearchService,
    build_hybrid_search_result,
)
from app.services.semantic_index_service import SemanticIndexService
from app.services.semantic_search_service import (
    SemanticSearchConfigError,
    SemanticSearchHit,
)
from app.services.trial_service import TrialService
from fastapi.testclient import TestClient

from tests.fixtures.semantic import make_trial

ADMIN_HEADERS = {"X-Admin-API-Key": "test-secret-admin-key"}


# ----------------------------------------------------------------------
# Stub retrieval components
# ----------------------------------------------------------------------
class _StubBM25:
    """Returns predetermined keyword hits (or raises) without a real index."""

    def __init__(self, hits: list[BM25SearchHit], error: Exception | None = None) -> None:
        self._hits = hits
        self._error = error

    def search(self, query, *, limit=None, **kwargs) -> list[BM25SearchHit]:
        if self._error is not None:
            raise self._error
        return list(self._hits)


class _StubSemantic:
    """Returns predetermined semantic hits (or raises) without a vector store."""

    def __init__(self, hits: list[SemanticSearchHit], error: Exception | None = None) -> None:
        self._hits = hits
        self._error = error

    def search(self, query, *, limit=None, filters=None) -> list[SemanticSearchHit]:
        if self._error is not None:
            raise self._error
        return list(self._hits)


def _bm25_hits(trials: list[Trial]) -> list[BM25SearchHit]:
    # Descending pseudo-scores preserve the given order; raw scores are fused by rank only.
    return [
        BM25SearchHit(trial_id=trial.id, score=float(len(trials) - index))
        for index, trial in enumerate(trials)
    ]


def _semantic_hits(trials: list[Trial]) -> list[SemanticSearchHit]:
    return [
        SemanticSearchHit(trial=trial, score=1.0 - index * 0.1)
        for index, trial in enumerate(trials)
    ]


def _service(session, settings, bm25, semantic) -> HybridSearchService:
    return HybridSearchService(session, bm25, semantic, settings)


def _no_signals(settings):
    return settings.model_copy(update={"hybrid_signals_enabled": False})


# ----------------------------------------------------------------------
# RRF fusion
# ----------------------------------------------------------------------
def test_hybrid_rrf_fusion_orders_and_dedupes(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000001", official_title="Trial A")
    b = make_trial(db_session, registry_id="NCT20000002", official_title="Trial B")
    c = make_trial(db_session, registry_id="NCT20000003", official_title="Trial C")

    settings = _no_signals(test_settings)
    bm25 = _StubBM25(_bm25_hits([a, b, c]))  # ranks A=1, B=2, C=3
    semantic = _StubSemantic(_semantic_hits([c, a]))  # ranks C=1, A=2
    outcome = _service(db_session, settings, bm25, semantic).search("anything")

    # RRF with k=60, weights=1: A=1/61+1/62, C=1/63+1/61, B=1/62
    assert [candidate.trial.id for candidate in outcome.candidates] == [a.id, c.id, b.id]
    assert outcome.candidates[0].rrf_score == pytest.approx(1 / 61 + 1 / 62, rel=1e-9)
    assert outcome.candidates[1].rrf_score == pytest.approx(1 / 63 + 1 / 61, rel=1e-9)
    assert outcome.candidates[2].rrf_score == pytest.approx(1 / 62, rel=1e-9)

    # A and C appear in both lists -> 2 duplicates removed.
    assert outcome.diagnostics.duplicates_removed == 2
    assert outcome.diagnostics.combined_result_count == 3

    # Ranks are preserved for debugging.
    top = outcome.candidates[0]
    assert (top.bm25_rank, top.semantic_rank) == (1, 2)


def test_hybrid_weighted_ranking_changes_order(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000011", official_title="Trial A")
    b = make_trial(db_session, registry_id="NCT20000012", official_title="Trial B")

    bm25 = _StubBM25(_bm25_hits([a, b]))  # A=1, B=2
    semantic = _StubSemantic(_semantic_hits([b, a]))  # B=1, A=2

    keyword_heavy = _no_signals(
        test_settings.model_copy(update={"hybrid_bm25_weight": 10.0, "hybrid_semantic_weight": 1.0})
    )
    ordered = _service(db_session, keyword_heavy, bm25, semantic).search("x")
    assert [candidate.trial.id for candidate in ordered.candidates] == [a.id, b.id]

    semantic_heavy = _no_signals(
        test_settings.model_copy(update={"hybrid_bm25_weight": 1.0, "hybrid_semantic_weight": 10.0})
    )
    ordered = _service(db_session, semantic_heavy, bm25, semantic).search("x")
    assert [candidate.trial.id for candidate in ordered.candidates] == [b.id, a.id]


def test_hybrid_configurable_rrf_k(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000021", official_title="Trial A")
    bm25 = _StubBM25(_bm25_hits([a]))
    semantic = _StubSemantic([])
    settings = _no_signals(test_settings.model_copy(update={"hybrid_rrf_k": 10}))
    outcome = _service(db_session, settings, bm25, semantic).search("x")
    assert outcome.candidates[0].rrf_score == pytest.approx(1 / 11, rel=1e-9)


# ----------------------------------------------------------------------
# Filters, missing records, empty queries
# ----------------------------------------------------------------------
def test_hybrid_filters_across_both_retrievers(db_session, test_settings) -> None:
    india = make_trial(
        db_session,
        registry_id="NCT20000031",
        official_title="Diabetes Trial India",
        conditions=["Type 2 Diabetes Mellitus"],
        recruitment_status="RECRUITING",
        locations=[("Mumbai", "India")],
    )
    usa = make_trial(
        db_session,
        registry_id="NCT20000032",
        official_title="Diabetes Trial USA",
        conditions=["Type 2 Diabetes Mellitus"],
        recruitment_status="COMPLETED",
        locations=[("Boston", "United States")],
    )
    bm25 = _StubBM25(_bm25_hits([india, usa]))
    semantic = _StubSemantic(_semantic_hits([india, usa]))
    service = _service(db_session, test_settings, bm25, semantic)

    outcome = service.search("diabetes", filters=HybridSearchFilters(country="India"))
    assert [candidate.trial.id for candidate in outcome.candidates] == [india.id]
    assert outcome.diagnostics.filtered_out_count == 1

    outcome = service.search(
        "diabetes", filters=HybridSearchFilters(recruitment_status="COMPLETED")
    )
    assert [candidate.trial.id for candidate in outcome.candidates] == [usa.id]


def test_hybrid_skips_missing_records(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000041", official_title="Trial A")
    ghost = BM25SearchHit(trial_id="does-not-exist", score=5.0)
    bm25 = _StubBM25([ghost, *_bm25_hits([a])])
    semantic = _StubSemantic(_semantic_hits([a]))
    outcome = _service(db_session, test_settings, bm25, semantic).search("trial")

    assert [candidate.trial.id for candidate in outcome.candidates] == [a.id]
    assert any("no longer exist" in notice for notice in outcome.diagnostics.notices)


def test_hybrid_empty_query_returns_no_results(db_session, test_settings) -> None:
    class _BoomBM25:
        def search(self, *args, **kwargs):  # pragma: no cover - must never be called
            raise AssertionError("BM25 must not be queried for an empty query")

    outcome = _service(db_session, test_settings, _BoomBM25(), _StubSemantic([])).search("   ")
    assert outcome.candidates == []
    assert outcome.diagnostics.combined_result_count == 0
    assert outcome.diagnostics.notices


# ----------------------------------------------------------------------
# Graceful degradation
# ----------------------------------------------------------------------
def test_hybrid_degrades_when_bm25_fails(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000051", official_title="Trial A")
    bm25 = _StubBM25([], error=RuntimeError("keyword backend exploded"))
    semantic = _StubSemantic(_semantic_hits([a]))
    outcome = _service(db_session, test_settings, bm25, semantic).search("trial")

    assert [candidate.trial.id for candidate in outcome.candidates] == [a.id]
    assert outcome.diagnostics.partial is True
    assert outcome.diagnostics.component_status["bm25"] == "failed"
    assert outcome.diagnostics.failed_components == ["bm25"]


def test_hybrid_degrades_when_semantic_disabled(db_session, test_settings) -> None:
    a = make_trial(db_session, registry_id="NCT20000052", official_title="Trial A")
    bm25 = _StubBM25(_bm25_hits([a]))
    semantic = _StubSemantic([], error=SemanticSearchConfigError("semantic disabled"))
    outcome = _service(db_session, test_settings, bm25, semantic).search("trial")

    assert [candidate.trial.id for candidate in outcome.candidates] == [a.id]
    assert outcome.diagnostics.partial is True
    assert outcome.diagnostics.component_status["semantic"] == "disabled"


def test_hybrid_degrades_when_bm25_config_error(db_session, test_settings) -> None:
    bm25 = _StubBM25([], error=BM25ConfigError("bm25 disabled"))
    semantic = _StubSemantic([])
    outcome = _service(db_session, test_settings, bm25, semantic).search("trial")
    assert outcome.diagnostics.component_status["bm25"] == "disabled"


def test_hybrid_raises_when_globally_disabled(db_session, test_settings) -> None:
    settings = test_settings.model_copy(update={"hybrid_search_enabled": False})
    service = _service(db_session, settings, _StubBM25([]), _StubSemantic([]))
    with pytest.raises(HybridSearchConfigError):
        service.search("trial")


# ----------------------------------------------------------------------
# Ranking signals and explanation
# ----------------------------------------------------------------------
def test_hybrid_condition_signal_fires_but_status_signal_does_not(
    db_session, test_settings
) -> None:
    a = make_trial(
        db_session,
        registry_id="NCT20000061",
        official_title="Study of Compound X in Type 2 Diabetes Mellitus",
        conditions=["Type 2 Diabetes Mellitus"],
        recruitment_status="RECRUITING",
    )
    bm25 = _StubBM25(_bm25_hits([a]))
    semantic = _StubSemantic(_semantic_hits([a]))
    outcome = _service(db_session, test_settings, bm25, semantic).search("diabetes")

    candidate = outcome.candidates[0]
    assert "condition" in candidate.signals
    # The registry-status signal weight defaults to 0 -> a recruiting registry
    # record must NOT be promoted on status alone.
    assert "recruitment_status" not in candidate.signals
    assert candidate.final_score > candidate.rrf_score


def test_hybrid_ranking_explanation_is_populated(db_session, test_settings) -> None:
    a = make_trial(
        db_session,
        registry_id="NCT20000071",
        official_title="Study of Compound X in Type 2 Diabetes Mellitus",
        conditions=["Type 2 Diabetes Mellitus"],
    )
    bm25 = _StubBM25(_bm25_hits([a]))
    semantic = _StubSemantic(_semantic_hits([a]))
    outcome = _service(db_session, test_settings, bm25, semantic).search("diabetes")

    result = build_hybrid_search_result(
        outcome.candidates[0], trial_service=TrialService(db_session, test_settings)
    )
    explanation = result.ranking_explanation
    assert set(explanation.matched_by) == {"bm25", "semantic"}
    assert explanation.bm25_rank == 1
    assert explanation.semantic_rank == 1
    assert "RRF" in explanation.summary
    assert result.final_score >= result.rrf_score


# ----------------------------------------------------------------------
# Public hybrid endpoint
# ----------------------------------------------------------------------
def _seed(session, settings):
    diabetes = make_trial(
        session,
        registry_id="NCT30000001",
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
        registry_id="NCT30000002",
        official_title="Study of Compound Y in Metastatic Breast Neoplasms",
        brief_summary="Evaluates an oncology regimen.",
        conditions=["Breast Neoplasms"],
        study_phase="PHASE2",
        recruitment_status="COMPLETED",
        locations=[("Boston", "United States")],
    )
    SemanticIndexService.from_settings(session, settings).run_index(
        trials=[diabetes, oncology], trigger=SyncTrigger.MANUAL, prune=False
    )
    return diabetes, oncology


def test_hybrid_endpoint_requires_query(client: TestClient) -> None:
    assert client.get("/api/v1/search/hybrid").status_code == 422
    assert client.get("/api/v1/search/hybrid", params={"q": ""}).status_code == 422


def test_hybrid_endpoint_validates_parameters(client: TestClient) -> None:
    assert client.get("/api/v1/search/hybrid", params={"q": "x", "limit": 0}).status_code == 422
    assert client.get("/api/v1/search/hybrid", params={"q": "x", "limit": 9999}).status_code == 422
    bad_status = client.get(
        "/api/v1/search/hybrid", params={"q": "x", "recruitment_status": "NOT_A_STATUS"}
    )
    assert bad_status.status_code == 422


def test_hybrid_endpoint_returns_structured_results(
    client: TestClient, db_session, test_settings
) -> None:
    diabetes, _ = _seed(db_session, test_settings)
    response = client.get("/api/v1/search/hybrid", params={"q": "type 2 diabetes"})
    assert response.status_code == 200

    body = response.json()
    assert body["query"] == "type 2 diabetes"
    assert body["total"] >= 1
    assert "not a clinical" in body["ranking_notice"].lower() or "retrieval relevance" in (
        body["ranking_notice"].lower()
    )
    assert set(body["component_status"]) == {"bm25", "semantic"}

    top = body["results"][0]
    assert top["trial_id"] == diabetes.id
    assert top["registry_id"] == "NCT30000001"
    assert top["registry_source"] == "clinicaltrials_gov"
    assert top["conditions"] == ["Type 2 Diabetes Mellitus"]
    assert top["recruitment_status"] == "RECRUITING"
    assert top["study_phase"] == "PHASE3"
    assert top["locations"] == ["Mumbai, India"]
    assert top["source_url"].endswith("NCT30000001")
    assert top["registry_last_updated_date"] == "2026-12-01"
    assert isinstance(top["final_score"], float)
    assert top["ranking_explanation"]["summary"]
    # Internal index details are never exposed.
    for hidden in ("embedding", "content_hash", "document_id", "document_variant"):
        assert hidden not in top


def test_hybrid_endpoint_applies_filters(client: TestClient, db_session, test_settings) -> None:
    _, oncology = _seed(db_session, test_settings)
    body = client.get(
        "/api/v1/search/hybrid",
        params={"q": "study", "recruitment_status": "COMPLETED"},
    ).json()
    assert [result["trial_id"] for result in body["results"]] == [oncology.id]
    assert body["applied_filters"]["recruitment_status"] == "COMPLETED"


def test_hybrid_endpoint_returns_503_when_disabled(client: TestClient, test_settings) -> None:
    disabled = test_settings.model_copy(update={"hybrid_search_enabled": False})
    app.dependency_overrides[get_settings] = lambda: disabled
    response = client.get("/api/v1/search/hybrid", params={"q": "diabetes"})
    assert response.status_code == 503


# ----------------------------------------------------------------------
# Admin hybrid endpoints
# ----------------------------------------------------------------------
def test_admin_hybrid_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/admin/hybrid/status").status_code == 401
    assert client.get("/api/v1/admin/hybrid/diagnostics", params={"q": "x"}).status_code == 401
    assert client.post("/api/v1/admin/hybrid/reindex", json={}).status_code == 401


def test_admin_hybrid_status_reports_configuration(
    client: TestClient, db_session, test_settings
) -> None:
    _seed(db_session, test_settings)
    client.post("/api/v1/admin/hybrid/reindex", json={}, headers=ADMIN_HEADERS)

    response = client.get("/api/v1/admin/hybrid/status", headers=ADMIN_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["bm25_enabled"] is True
    assert body["bm25_documents"] >= 1
    assert body["semantic_documents"] >= 1
    assert body["ranking_config"]["rrf_k"] == test_settings.hybrid_rrf_k


def test_admin_hybrid_reindex_rebuilds_keyword_index(
    client: TestClient, db_session, test_settings
) -> None:
    _seed(db_session, test_settings)
    response = client.post("/api/v1/admin/hybrid/reindex", json={}, headers=ADMIN_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["trials_indexed"] == 2
    assert body["documents_indexed"] >= 2


def test_admin_hybrid_diagnostics_returns_breakdown(
    client: TestClient, db_session, test_settings
) -> None:
    _seed(db_session, test_settings)
    client.post("/api/v1/admin/hybrid/reindex", json={}, headers=ADMIN_HEADERS)

    response = client.get(
        "/api/v1/admin/hybrid/diagnostics", params={"q": "diabetes"}, headers=ADMIN_HEADERS
    )
    assert response.status_code == 200
    body = response.json()
    diagnostics = body["diagnostics"]
    assert diagnostics["bm25_result_count"] >= 1
    assert "retrieval_latency_ms" in diagnostics
    assert set(diagnostics["component_status"]) == {"bm25", "semantic"}
    assert "ranking_config" in diagnostics
    assert "results" in body


def test_hybrid_routes_are_registered(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/search/hybrid" in paths
    assert "/api/v1/admin/hybrid/status" in paths
    assert "/api/v1/admin/hybrid/diagnostics" in paths
    assert "/api/v1/admin/hybrid/reindex" in paths
