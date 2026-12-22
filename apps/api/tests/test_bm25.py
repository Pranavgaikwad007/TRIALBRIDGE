"""Tests for the BM25 keyword retrieval engine (tokenizer, index and service).

All records are synthetic fixtures and never represent real clinical trials.
"""

from __future__ import annotations

from app.integrations.bm25 import (
    BM25Document,
    InMemoryBM25Index,
    tokenize,
)
from app.models.enums import DocumentVariant
from app.services.bm25_index_service import BM25ConfigError, BM25IndexService

from tests.fixtures.semantic import make_trial

# ----------------------------------------------------------------------
# Tokenizer
# ----------------------------------------------------------------------


def test_tokenizer_lowercases_and_splits_alphanumerics() -> None:
    assert tokenize("Phase 3 Study-of Compound X") == [
        "phase",
        "3",
        "study",
        "of",
        "compound",
        "x",
    ]


def test_tokenizer_expands_curated_abbreviations() -> None:
    tokens = tokenize("T2DM")
    assert "t2dm" in tokens  # the original token is always kept
    assert "diabetes" in tokens
    assert "mellitus" in tokens


def test_tokenizer_handles_empty_and_non_string_input() -> None:
    assert tokenize("") == []
    assert tokenize(None) == []  # type: ignore[arg-type]


# ----------------------------------------------------------------------
# In-memory Okapi BM25 index
# ----------------------------------------------------------------------


def _doc(document_id: str, trial_id: str, text: str, **metadata: object) -> BM25Document:
    return BM25Document(id=document_id, trial_id=trial_id, text=text, metadata=dict(metadata))


def test_bm25_index_ranks_matching_document_first() -> None:
    index = InMemoryBM25Index()
    index.index(
        [
            _doc("t1::OVERVIEW", "t1", "type 2 diabetes mellitus glucose control"),
            _doc("t2::OVERVIEW", "t2", "metastatic breast cancer chemotherapy"),
        ]
    )
    hits = index.query("diabetes", limit=10)
    assert [hit.trial_id for hit in hits] == ["t1"]
    assert hits[0].score > 0.0


def test_bm25_index_returns_no_hits_for_unmatched_terms() -> None:
    index = InMemoryBM25Index()
    index.index([_doc("t1::OVERVIEW", "t1", "diabetes")])
    assert index.query("oncology", limit=10) == []


def test_bm25_index_applies_scalar_where_filter() -> None:
    index = InMemoryBM25Index()
    index.index(
        [
            _doc("t1::OVERVIEW", "t1", "diabetes", recruitment_status="RECRUITING"),
            _doc("t2::OVERVIEW", "t2", "diabetes", recruitment_status="COMPLETED"),
        ]
    )
    hits = index.query("diabetes", limit=10, where={"recruitment_status": "COMPLETED"})
    assert [hit.trial_id for hit in hits] == ["t2"]


def test_bm25_index_delete_and_count_and_reset() -> None:
    index = InMemoryBM25Index()
    index.index([_doc("t1::OVERVIEW", "t1", "diabetes")])
    assert index.count() == 1
    assert index.delete(["t1::OVERVIEW"]) == 1
    assert index.count() == 0
    index.index([_doc("t2::OVERVIEW", "t2", "diabetes")])
    index.reset()
    assert index.count() == 0
    assert index.query("diabetes", limit=10) == []


def test_bm25_index_rejects_invalid_parameters() -> None:
    import pytest

    with pytest.raises(ValueError):
        InMemoryBM25Index(k1=0.0)
    with pytest.raises(ValueError):
        InMemoryBM25Index(b=1.5)


# ----------------------------------------------------------------------
# BM25IndexService
# ----------------------------------------------------------------------


def _service(session, settings) -> BM25IndexService:
    return BM25IndexService.from_settings(session, settings)


def test_service_indexes_stable_document_ids(db_session, test_settings) -> None:
    trial = make_trial(
        db_session,
        registry_id="NCT10000001",
        official_title="Study of Compound X in Type 2 Diabetes Mellitus",
        brief_summary="A glucose-lowering therapy.",
        conditions=["Type 2 Diabetes Mellitus"],
        eligibility_criteria_raw="Inclusion: adults with diabetes.",
    )
    service = _service(db_session, test_settings)
    documents_indexed = service.index_trials([trial])

    expected_ids = {f"{trial.id}::{variant.value}" for variant in DocumentVariant}
    assert documents_indexed == len(expected_ids)
    assert set(service.index.list_ids()) == expected_ids


def test_service_reindex_is_idempotent(db_session, test_settings) -> None:
    trial = make_trial(
        db_session,
        registry_id="NCT10000002",
        official_title="Study of Compound Y",
        brief_summary="Summary text.",
    )
    service = _service(db_session, test_settings)
    first = service.index_trials([trial])
    count_after_first = service.index.count()
    service.index_trials([trial])
    assert service.index.count() == count_after_first
    assert first == service.index.count()


def test_service_removes_obsolete_variant_documents(db_session, test_settings) -> None:
    trial = make_trial(
        db_session,
        registry_id="NCT10000003",
        official_title="Study of Compound Z",
        eligibility_criteria_raw="Inclusion: adults.",
    )
    service = _service(db_session, test_settings)
    service.index_trials([trial])
    eligibility_id = f"{trial.id}::{DocumentVariant.ELIGIBILITY.value}"
    assert eligibility_id in service.index.list_ids()

    # Clear the eligibility text: the stale document must be removed on re-index.
    trial.eligibility_criteria_raw = None
    db_session.commit()
    service.index_trials([trial])
    assert eligibility_id not in service.index.list_ids()


def test_service_search_returns_best_score_per_trial(db_session, test_settings) -> None:
    trial = make_trial(
        db_session,
        registry_id="NCT10000004",
        official_title="Diabetes study",
        brief_summary="Diabetes diabetes diabetes.",
    )
    service = _service(db_session, test_settings)
    service.rebuild(trials=[trial])

    hits = service.search("diabetes", limit=10)
    assert len(hits) == 1
    assert hits[0].trial_id == trial.id
    assert hits[0].score > 0.0


def test_service_search_honours_filters(db_session, test_settings) -> None:
    diabetes = make_trial(
        db_session,
        registry_id="NCT10000005",
        official_title="Diabetes study",
        conditions=["Type 2 Diabetes Mellitus"],
        study_phase="PHASE3",
        recruitment_status="RECRUITING",
        locations=[("Mumbai", "India")],
    )
    oncology = make_trial(
        db_session,
        registry_id="NCT10000006",
        official_title="Diabetes and cancer study",
        conditions=["Breast Neoplasms"],
        study_phase="PHASE2",
        recruitment_status="COMPLETED",
        locations=[("Boston", "United States")],
    )
    service = _service(db_session, test_settings)
    service.rebuild(trials=[diabetes, oncology])

    def cited(hits) -> set[str]:
        return {hit.trial_id for hit in hits}

    assert cited(service.search("study", limit=10, recruitment_status="COMPLETED")) == {oncology.id}
    assert cited(service.search("study", limit=10, country="India")) == {diabetes.id}
    assert cited(service.search("study", limit=10, study_phase="PHASE3")) == {diabetes.id}
    assert cited(service.search("study", limit=10, condition="Breast Neoplasms")) == {oncology.id}


def test_service_rebuild_from_postgres(db_session, test_settings) -> None:
    make_trial(db_session, registry_id="NCT10000007", official_title="Diabetes study")
    service = _service(db_session, test_settings)
    stats = service.rebuild()
    assert stats.trials_indexed == 1
    assert stats.documents_indexed >= 1
    assert service.index.count() == stats.documents_indexed


def test_service_search_raises_when_disabled(db_session, test_settings) -> None:
    disabled = test_settings.model_copy(update={"bm25_enabled": False})
    service = BM25IndexService.from_settings(db_session, disabled)
    import pytest

    with pytest.raises(BM25ConfigError):
        service.search("diabetes")


def test_service_search_empty_query_returns_empty(db_session, test_settings) -> None:
    service = _service(db_session, test_settings)
    assert service.search("   ") == []
