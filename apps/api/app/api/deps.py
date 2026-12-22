"""Reusable FastAPI dependency providers."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.integrations.bm25 import BM25Index
from app.integrations.bm25 import get_bm25_index as _get_bm25_index
from app.integrations.registries.clinicaltrials_gov import ClinicalTrialsGovConnector
from app.integrations.vector_store import VectorStore
from app.integrations.vector_store import get_vector_store as _get_vector_store
from app.services.bm25_index_service import BM25IndexService
from app.services.eligibility_criteria_service import EligibilityCriteriaService
from app.services.eligibility_matching_service import EligibilityMatchingService
from app.services.embedding_service import EmbeddingModel
from app.services.embedding_service import get_embedding_model as _get_embedding_model
from app.services.hybrid_search_service import HybridSearchService
from app.services.patient_service import PatientProfileService
from app.services.semantic_index_service import SemanticIndexService
from app.services.semantic_search_service import SemanticSearchService
from app.services.geocoding_service import GeocodingService
from app.services.site_service import SiteService


def get_clinicaltrials_connector(
    settings: Settings = Depends(get_settings),
) -> Generator[ClinicalTrialsGovConnector, None, None]:
    """Provide a scoped ClinicalTrials.gov API v2 connector."""
    connector = ClinicalTrialsGovConnector(
        base_url=settings.clinicaltrials_api_base_url,
        timeout_seconds=settings.clinicaltrials_timeout_seconds,
        max_retries=settings.clinicaltrials_max_retries,
        retry_backoff_seconds=settings.clinicaltrials_retry_backoff_seconds,
        user_agent=settings.clinicaltrials_user_agent,
    )
    try:
        yield connector
    finally:
        connector.close()


def get_embedding_model(settings: Settings = Depends(get_settings)) -> EmbeddingModel:
    """Provide the process-cached embedding model selected by configuration."""
    return _get_embedding_model(settings)


def get_vector_store(settings: Settings = Depends(get_settings)) -> VectorStore:
    """Provide the process-cached vector store selected by configuration."""
    return _get_vector_store(settings)


def get_semantic_index_service(
    db: Session = Depends(get_db),
    model: EmbeddingModel = Depends(get_embedding_model),
    store: VectorStore = Depends(get_vector_store),
    settings: Settings = Depends(get_settings),
) -> SemanticIndexService:
    """Provide a semantic indexing service bound to the request session."""
    return SemanticIndexService(db, model, store, settings)


def get_semantic_search_service(
    db: Session = Depends(get_db),
    model: EmbeddingModel = Depends(get_embedding_model),
    store: VectorStore = Depends(get_vector_store),
    settings: Settings = Depends(get_settings),
) -> SemanticSearchService:
    """Provide a semantic retrieval service bound to the request session."""
    return SemanticSearchService(db, model, store, settings)


def get_bm25_index(settings: Settings = Depends(get_settings)) -> BM25Index:
    """Provide the process-cached BM25 keyword index selected by configuration."""
    return _get_bm25_index(settings)


def get_bm25_index_service(
    db: Session = Depends(get_db),
    index: BM25Index = Depends(get_bm25_index),
    settings: Settings = Depends(get_settings),
) -> BM25IndexService:
    """Provide a keyword (BM25) retrieval service bound to the request session."""
    return BM25IndexService(db, index, settings)


def get_hybrid_search_service(
    db: Session = Depends(get_db),
    bm25: BM25IndexService = Depends(get_bm25_index_service),
    semantic: SemanticSearchService = Depends(get_semantic_search_service),
    settings: Settings = Depends(get_settings),
) -> HybridSearchService:
    """Provide a hybrid retrieval service combining BM25 and semantic retrieval."""
    return HybridSearchService(db, bm25, semantic, settings)


def get_patient_profile_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PatientProfileService:
    """Provide a patient-profile service bound to the request session."""
    return PatientProfileService(db, settings)


def get_eligibility_criteria_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EligibilityCriteriaService:
    """Provide the structured eligibility-criteria extraction service."""
    return EligibilityCriteriaService(db, settings)


def get_eligibility_matching_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    hybrid: HybridSearchService = Depends(get_hybrid_search_service),
    criteria: EligibilityCriteriaService = Depends(get_eligibility_criteria_service),
) -> EligibilityMatchingService:
    """Provide the explainable patient-to-trial matching service.

    Trial discovery is delegated to the existing hybrid search engine and
    criteria extraction to the shared criteria service, so matching never
    evaluates every trial.
    """
    return EligibilityMatchingService(
        db, settings, hybrid=hybrid, criteria_service=criteria
    )


def get_site_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SiteService:
    """Provide a research-centre discovery service bound to the request session."""
    return SiteService(db, settings)


def get_geocoding_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GeocodingService:
    """Provide a geocoding service bound to the request session."""
    return GeocodingService(db, settings)
