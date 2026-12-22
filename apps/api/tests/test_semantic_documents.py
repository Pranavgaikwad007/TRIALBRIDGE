"""Tests for trial document preparation (searchable representations)."""

from __future__ import annotations

from app.models.enums import DocumentVariant
from app.services.trial_document_service import (
    build_document,
    build_documents,
    document_id_for,
    hash_document_text,
)

from tests.fixtures.semantic import make_trial


def _rich_trial(session):
    return make_trial(
        session,
        registry_id="NCT00000001",
        official_title="A Phase 3 Study of Compound X in Type 2 Diabetes Mellitus",
        brief_summary="Evaluates a novel oral glucose-lowering therapy.",
        detailed_description="Randomized, double-blind, placebo-controlled protocol.",
        conditions=["Type 2 Diabetes Mellitus", "Metabolic Syndrome"],
        keywords=["diabetes", "glucose"],
        interventions=[
            {"type": "DRUG", "name": "Compound X", "description": "Once-daily oral tablet"}
        ],
        eligibility_criteria_raw="Inclusion Criteria:\n- Age 18 to 75 years\nExclusion: pregnancy",
        study_phase="PHASE3",
        phases=["PHASE3"],
        locations=[("Mumbai", "India"), ("Boston", "United States")],
    )


def test_documents_separate_overview_conditions_and_eligibility(db_session) -> None:
    trial = _rich_trial(db_session)
    documents = build_documents(trial)
    variants = {document.variant for document in documents}
    assert variants == {
        DocumentVariant.OVERVIEW,
        DocumentVariant.CONDITIONS_INTERVENTIONS,
        DocumentVariant.ELIGIBILITY,
    }

    overview = next(d for d in documents if d.variant == DocumentVariant.OVERVIEW)
    conditions = next(d for d in documents if d.variant == DocumentVariant.CONDITIONS_INTERVENTIONS)
    eligibility = next(d for d in documents if d.variant == DocumentVariant.ELIGIBILITY)

    # Each document is focused rather than one flattened string.
    assert "Type 2 Diabetes Mellitus" in overview.text
    assert "Interventions:" in conditions.text
    assert "Compound X" in conditions.text
    assert "Exclusion" in eligibility.text
    # The overview must not smuggle in the raw eligibility blob.
    assert "Exclusion" not in overview.text


def test_documents_preserve_source_provenance(db_session) -> None:
    trial = _rich_trial(db_session)
    documents = build_documents(trial)
    for document in documents:
        assert document.document_id == document_id_for(trial.id, document.variant)
        assert document.metadata["trial_id"] == trial.id
        assert document.metadata["registry_source"] == "clinicaltrials_gov"
        assert document.metadata["registry_id"] == "NCT00000001"
        assert document.metadata["document_variant"] == document.variant.value
        assert document.metadata["content_hash"] == document.content_hash
        assert document.metadata["source_url"] == trial.registry_url


def test_document_metadata_is_scalar_and_filterable(db_session) -> None:
    trial = _rich_trial(db_session)
    documents = build_documents(trial)
    for document in documents:
        for value in document.metadata.values():
            assert not isinstance(value, (dict, list))
    overview = next(d for d in documents if d.variant == DocumentVariant.OVERVIEW)
    assert overview.metadata["recruitment_status"] == "RECRUITING"
    assert overview.metadata["study_phase"] == "PHASE3"
    assert set(overview.metadata["countries_csv"].split("|")) == {"India", "United States"}
    assert "Type 2 Diabetes Mellitus" in overview.metadata["conditions_csv"].split("|")


def test_content_hash_is_deterministic_for_identical_text(db_session) -> None:
    trial = _rich_trial(db_session)
    first = build_document(trial, DocumentVariant.OVERVIEW)
    second = build_document(trial, DocumentVariant.OVERVIEW)
    assert first is not None and second is not None
    assert first.content_hash == second.content_hash == hash_document_text(first.text)


def test_empty_variants_are_omitted(db_session) -> None:
    trial = make_trial(
        db_session,
        registry_id="NCT00000002",
        official_title="Minimal Study Record",
    )
    assert build_document(trial, DocumentVariant.ELIGIBILITY) is None
    documents = build_documents(trial)
    assert {document.variant for document in documents} == {DocumentVariant.OVERVIEW}
