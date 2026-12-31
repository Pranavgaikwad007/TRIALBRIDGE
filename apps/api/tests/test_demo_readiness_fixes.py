"""Regression tests for /api/v1/trials?q= filtering and BM25 restart recovery."""

from __future__ import annotations

from app.integrations.bm25.in_memory import InMemoryBM25Index
from app.repositories.registry_sync_repository import RegistrySyncRepository
from app.repositories.trial_repository import TrialRepository
from app.services.bm25_index_service import BM25IndexService
from app.services.normalizer import normalize_clinicaltrials_gov_study
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.fixtures.clinicaltrials_samples import SAMPLE_STUDY_1, SAMPLE_STUDY_2, clone_study


def _seed(db_session: Session) -> None:
    RegistrySyncRepository(db_session).ensure_default_registries()
    repo = TrialRepository(db_session)
    repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_1)))
    repo.upsert(normalize_clinicaltrials_gov_study(clone_study(SAMPLE_STUDY_2)))
    db_session.commit()


def test_list_trials_filters_by_q_param_and_preserves_default(
    client: TestClient, db_session: Session
) -> None:
    _seed(db_session)

    all_resp = client.get("/api/v1/trials?page=1&page_size=10")
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] == 2

    diabetes_resp = client.get("/api/v1/trials?q=diabetes&page=1&page_size=10")
    assert diabetes_resp.status_code == 200
    body = diabetes_resp.json()
    assert body["total"] == 1
    assert body["items"][0]["registry_id"] == "NCT00000001"

    pune_resp = client.get("/api/v1/trials?q=Pune&page=1&page_size=10")
    assert pune_resp.status_code == 200
    assert pune_resp.json()["total"] == 1
    assert pune_resp.json()["items"][0]["registry_id"] == "NCT00000002"

    none_resp = client.get("/api/v1/trials?q=nonexistentconditionxyz&page=1&page_size=10")
    assert none_resp.status_code == 200
    assert none_resp.json()["total"] == 0


def test_bm25_ensure_index_rebuilds_from_db_after_restart(db_session: Session) -> None:
    _seed(db_session)
    empty_index = InMemoryBM25Index()
    assert empty_index.count() == 0

    service = BM25IndexService(db_session, empty_index)
    hits = service.search("diabetes", limit=5)
    assert empty_index.count() > 0
    assert len(hits) == 1


def test_admin_hybrid_reindex_remains_protected(client: TestClient) -> None:
    unauth = client.post("/api/v1/admin/hybrid/reindex", json={})
    assert unauth.status_code == 401
