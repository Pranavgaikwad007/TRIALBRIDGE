"""Tests for semantic indexing: insertion, deduplication, re-indexing, retrieval."""

from __future__ import annotations

from app.core.config import Settings
from app.integrations.vector_store import get_vector_store
from app.models.enums import IndexRunStatus
from app.repositories.semantic_index_repository import SemanticIndexRepository
from app.services import sync_service
from app.services.semantic_index_service import SemanticIndexService
from app.services.semantic_search_service import (
    SemanticSearchFilters,
    SemanticSearchService,
)

from tests.fixtures.registry_fakes import FakeClinicalTrialsConnector
from tests.fixtures.semantic import make_trial


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "app_env": "test",
        "database_url": "sqlite:///:memory:",
        "embedding_provider": "deterministic",
        "vector_store_provider": "memory",
        "deterministic_embedding_dimension": 128,
    }
    base.update(overrides)
    return Settings(**base)


def _indexer(session, settings):
    return SemanticIndexService.from_settings(session, settings)


def _searcher(session, settings):
    return SemanticSearchService.from_settings(session, settings)


def _diabetes_trial(session):
    return make_trial(
        session,
        registry_id="NCT00000001",
        official_title="Phase 3 Study of Compound X in Type 2 Diabetes Mellitus",
        brief_summary="Evaluates a novel glucose-lowering therapy in diabetes.",
        conditions=["Type 2 Diabetes Mellitus"],
        keywords=["diabetes", "glucose"],
        eligibility_criteria_raw="Inclusion: adults aged 18 to 75 with diabetes.",
        study_phase="PHASE3",
        recruitment_status="RECRUITING",
        locations=[("Mumbai", "India")],
    )


def _oncology_trial(session):
    return make_trial(
        session,
        registry_id="NCT00000002",
        official_title="Study of Compound Y in Metastatic Breast Neoplasms",
        brief_summary="Evaluates an oncology regimen in breast carcinoma.",
        conditions=["Breast Neoplasms"],
        keywords=["oncology", "carcinoma"],
        study_phase="PHASE2",
        recruitment_status="COMPLETED",
        locations=[("Boston", "United States")],
    )


def test_index_trial_stores_vectors_and_records(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    service = _indexer(db_session, settings)

    run = service.run_index(trials=[trial])

    assert run.status == IndexRunStatus.COMPLETED.value
    assert run.indexed_count == 3
    assert run.skipped_count == 0
    assert run.failed_count == 0
    store = get_vector_store(settings)
    assert store.count() == 3
    records = SemanticIndexRepository(db_session).list_records_for_trial(trial.id)
    assert len(records) == 3


def test_reindexing_unchanged_trial_skips_embedding(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    service = _indexer(db_session, settings)
    service.run_index(trials=[trial])

    second = service.run_index(trials=[trial])

    assert second.indexed_count == 0
    assert second.skipped_count == 3
    assert get_vector_store(settings).count() == 3


def test_changed_document_triggers_reindex(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    service = _indexer(db_session, settings)
    service.run_index(trials=[trial])

    trial.brief_summary = "Now evaluates a long-acting injectable glucose-lowering therapy."
    trial.content_hash = "hash-changed"
    db_session.commit()

    run = service.run_index(trials=[trial])

    assert run.indexed_count >= 1
    assert run.skipped_count >= 1
    # The changed overview document is stored exactly once (upsert by stable id).
    assert get_vector_store(settings).count() == 3


def test_duplicate_indexing_does_not_create_duplicate_vectors(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    service = _indexer(db_session, settings)
    service.index_trial(trial)
    service.index_trial(trial, force=True)
    assert get_vector_store(settings).count() == 3


def test_incremental_index_preserves_other_trials_vectors(db_session) -> None:
    settings = _settings()
    diabetes = _diabetes_trial(db_session)
    oncology = _oncology_trial(db_session)
    service = _indexer(db_session, settings)
    service.run_index(trials=[diabetes])
    service.run_index(trials=[oncology])
    # 3 documents for the diabetes trial + 2 for the (eligibility-free) oncology trial.
    assert get_vector_store(settings).count() == 5


def test_prune_removes_stale_vectors_for_deleted_trials(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    service = _indexer(db_session, settings)
    service.run_index(trials=[trial])
    assert get_vector_store(settings).count() == 3

    db_session.delete(trial)
    db_session.commit()

    run = service.run_index()
    assert run.stale_removed_count == 3
    assert get_vector_store(settings).count() == 0


def test_search_resolves_hits_to_postgres_with_scores(db_session) -> None:
    settings = _settings()
    diabetes = _diabetes_trial(db_session)
    oncology = _oncology_trial(db_session)
    _indexer(db_session, settings).run_index(trials=[diabetes, oncology])

    hits = _searcher(db_session, settings).search("type 2 diabetes mellitus")

    assert hits
    assert hits[0].trial.id == diabetes.id
    assert hits[0].score > 0.0
    assert hits[0].trial.registry_id == "NCT00000001"


def test_search_skips_hits_for_missing_database_records(db_session) -> None:
    settings = _settings()
    trial = _diabetes_trial(db_session)
    _indexer(db_session, settings).run_index(trials=[trial])

    # Remove the authoritative record but leave the derived vector in place.
    db_session.delete(trial)
    db_session.commit()

    hits = _searcher(db_session, settings).search("diabetes mellitus")
    assert hits == []


def test_search_filters_by_recruitment_status(db_session) -> None:
    settings = _settings()
    diabetes = _diabetes_trial(db_session)
    oncology = _oncology_trial(db_session)
    _indexer(db_session, settings).run_index(trials=[diabetes, oncology])

    hits = _searcher(db_session, settings).search(
        "trial", filters=SemanticSearchFilters(recruitment_status="COMPLETED")
    )
    assert [hit.trial.id for hit in hits] == [oncology.id]


def test_search_post_filters_by_country_and_phase(db_session) -> None:
    settings = _settings()
    diabetes = _diabetes_trial(db_session)
    oncology = _oncology_trial(db_session)
    _indexer(db_session, settings).run_index(trials=[diabetes, oncology])
    searcher = _searcher(db_session, settings)

    india = searcher.search("study", filters=SemanticSearchFilters(country="India"))
    assert [hit.trial.id for hit in india] == [diabetes.id]

    phase2 = searcher.search("study", filters=SemanticSearchFilters(study_phase="PHASE2"))
    assert [hit.trial.id for hit in phase2] == [oncology.id]


def test_sync_hook_indexes_newly_ingested_trials(db_session) -> None:
    settings = _settings(semantic_index_on_sync=True, sync_retry_attempts=0)
    run = sync_service.run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=settings,
        connector=FakeClinicalTrialsConnector(),
        max_studies=5,
        max_pages=2,
    )
    assert run.status in ("COMPLETED", "COMPLETED_WITH_ERRORS")
    assert get_vector_store(settings).count() > 0
    latest = SemanticIndexRepository(db_session).get_latest_run()
    assert latest is not None
    assert latest.indexed_count > 0


def test_sync_hook_is_disabled_by_default(db_session) -> None:
    settings = _settings()
    assert settings.semantic_index_on_sync is False
    sync_service.run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=settings,
        connector=FakeClinicalTrialsConnector(),
        max_studies=5,
        max_pages=2,
    )
    assert get_vector_store(settings).count() == 0
    assert SemanticIndexRepository(db_session).get_latest_run() is None


def test_sync_hook_refreshes_keyword_index(db_session) -> None:
    from app.integrations.bm25 import get_bm25_index

    settings = _settings(sync_retry_attempts=0)
    run = sync_service.run_registry_sync(
        db_session,
        "clinicaltrials_gov",
        settings=settings,
        connector=FakeClinicalTrialsConnector(),
        max_studies=5,
        max_pages=2,
    )
    assert run.status in ("COMPLETED", "COMPLETED_WITH_ERRORS")
    # The keyword (BM25) index is refreshed for changed trials after every sync,
    # independent of the semantic opt-in flag.
    assert get_bm25_index(settings).count() > 0
    assert get_vector_store(settings).count() == 0
