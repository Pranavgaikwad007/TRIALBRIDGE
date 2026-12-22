"""Pydantic schemas for semantic search and semantic index administration.

Internal embedding details (model weights, vectors, content hashes) are never
exposed by the public search response. Similarity scores are documented as a
discovery signal, not a clinical eligibility decision.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.trial import TrialFreshnessResponse

SIMILARITY_NOTICE = (
    "Similarity scores measure semantic closeness between the query text and the "
    "indexed trial documents. They are a discovery signal only and are NOT a "
    "clinical eligibility assessment or a probability of enrolment success."
)


class SemanticSearchResult(BaseModel):
    """One semantically relevant trial with its similarity score and provenance."""

    trial_id: str
    registry_source: str
    registry_id: str
    title: str
    brief_summary: str | None = None
    conditions: list[str] = Field(default_factory=list)
    recruitment_status: str
    study_phase: str | None = None
    locations: list[str] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    similarity_score: float = Field(
        description=(
            "Cosine similarity in [-1, 1] between the query and the indexed "
            "documents. A discovery signal only; not clinical eligibility."
        )
    )
    source_url: str
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None
    freshness: TrialFreshnessResponse | None = None


class SemanticSearchResponse(BaseModel):
    """Envelope for a semantic search response."""

    query: str
    limit: int
    total: int
    results: list[SemanticSearchResult] = Field(default_factory=list)
    applied_filters: dict[str, str] = Field(default_factory=dict)
    similarity_notice: str = SIMILARITY_NOTICE


class SemanticReindexRequest(BaseModel):
    """Request body for an administrative semantic (re-)indexing run."""

    rebuild: bool = Field(
        default=False,
        description="Wipe the stored vectors and re-embed every document from scratch.",
    )
    prune: bool = Field(
        default=True,
        description="Remove vectors that no longer correspond to any trial document.",
    )
    limit: int | None = Field(
        default=None,
        ge=1,
        le=100000,
        description="Optional cap on the number of trials processed in this run.",
    )


class SemanticIndexRunResponse(BaseModel):
    """Audit summary of a semantic indexing run."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    trigger: str
    status: str
    embedding_provider: str | None = None
    embedding_model: str | None = None
    embedding_model_version: str | None = None
    embedding_dimension: int | None = None
    total_trials: int
    total_documents: int
    indexed_count: int
    skipped_count: int
    failed_count: int
    stale_removed_count: int
    started_at: datetime
    completed_at: datetime | None = None
    error_message: str | None = None


class SemanticIndexStatusResponse(BaseModel):
    """Administrative snapshot of semantic index health and configuration."""

    enabled: bool
    vector_store_provider: str
    embedding_provider: str
    embedding_model: str
    embedding_model_version: str | None = None
    embedding_dimension: int
    indexed_documents: int
    records_by_status: dict[str, int] = Field(default_factory=dict)
    latest_run: SemanticIndexRunResponse | None = None
