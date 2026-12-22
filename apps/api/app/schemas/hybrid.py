"""Pydantic schemas for hybrid (keyword + semantic) trial search.

Hybrid ranking combines keyword (BM25) and semantic (vector) retrieval. Ranking
scores describe *retrieval relevance* only: they are never a clinical
eligibility assessment, a medical suitability score, a diagnosis, or a treatment
recommendation. Internal embedding vectors, BM25 index internals and content
hashes are never exposed.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.trial import TrialFreshnessResponse
from app.services.multilingual_query import QueryUnderstanding

RANKING_NOTICE = (
    "Hybrid ranking combines keyword (BM25) and semantic (vector) retrieval with "
    "Reciprocal Rank Fusion and optional relevance signals. Scores measure "
    "retrieval relevance only and are NOT a clinical eligibility assessment, a "
    "medical suitability score, a diagnosis, or a treatment recommendation. "
    "Registry recruitment status never confirms hospital-level site availability."
)


class RankingExplanation(BaseModel):
    """Human- and machine-readable justification for a result's position."""

    matched_by: list[str] = Field(
        default_factory=list,
        description="Retrieval components that returned this trial (bm25 / semantic).",
    )
    bm25_rank: int | None = Field(
        default=None, description="1-based rank in the BM25 keyword result list."
    )
    semantic_rank: int | None = Field(
        default=None, description="1-based rank in the semantic vector result list."
    )
    rrf_score: float = Field(description="Reciprocal Rank Fusion component of the final score.")
    signal_boost: float = Field(
        description="Combined, weighted contribution of the optional ranking signals."
    )
    signals: dict[str, float] = Field(
        default_factory=dict,
        description="Per-signal contribution (weight × value) that fired for this trial.",
    )
    summary: str = Field(description="One-line explanation of why this result appeared.")


class HybridSearchResult(BaseModel):
    """One fused, ranked trial result with its component ranks and explanation."""

    trial_id: str
    registry_source: str
    registry_id: str
    title: str
    conditions: list[str] = Field(default_factory=list)
    brief_summary: str | None = None
    recruitment_status: str
    study_phase: str | None = None
    locations: list[str] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    source_url: str
    registry_last_updated_date: date | None = None
    registry_last_updated_raw: str | None = None
    distance_km: float | None = Field(
        default=None,
        description=(
            "Distance in kilometres from the user-supplied coordinates to the "
            "nearest known trial site. Present only when a proximity filter was "
            "applied and a site has known coordinates."
        ),
    )
    final_score: float = Field(description="Final fused ranking score (higher is more relevant).")
    rrf_score: float = Field(description="Reciprocal Rank Fusion component of the final score.")
    signal_boost: float = Field(description="Weighted ranking-signal contribution (fraction).")
    bm25_rank: int | None = Field(default=None, description="Keyword (BM25) rank, if returned.")
    bm25_score: float | None = Field(
        default=None, description="Raw BM25 keyword score, if returned."
    )
    semantic_rank: int | None = Field(
        default=None, description="Semantic vector rank, if returned."
    )
    semantic_similarity: float | None = Field(
        default=None,
        description="Cosine similarity from semantic retrieval, if the trial was returned.",
    )
    ranking_explanation: RankingExplanation
    freshness: TrialFreshnessResponse | None = None


class HybridSearchResponse(BaseModel):
    """Envelope for a hybrid search response."""

    query: str
    query_understanding: QueryUnderstanding | None = None
    limit: int
    total: int
    results: list[HybridSearchResult] = Field(default_factory=list)
    applied_filters: dict[str, str] = Field(default_factory=dict)
    partial: bool = Field(
        default=False,
        description="True when one retrieval component failed or was unavailable.",
    )
    component_status: dict[str, str] = Field(
        default_factory=dict,
        description="Per-retrieval-component status: ok / failed / disabled.",
    )
    ranking_notice: str = RANKING_NOTICE


class HybridSearchDiagnostics(BaseModel):
    """Internal/admin diagnostics for a single hybrid search execution."""

    query: str
    bm25_result_count: int = Field(description="Trial-level keyword hits returned by BM25.")
    semantic_result_count: int = Field(description="Trial-level hits returned by semantic search.")
    combined_result_count: int = Field(description="Unique trials seen across both retrievers.")
    duplicates_removed: int = Field(
        description="Trials returned by both retrievers (deduplicated)."
    )
    filtered_out_count: int = Field(description="Candidates removed by relevance-aware filters.")
    returned_count: int = Field(description="Results returned after ranking and limiting.")
    retrieval_latency_ms: dict[str, int] = Field(
        default_factory=dict,
        description="Per-component and total retrieval latency in milliseconds.",
    )
    ranking_config: dict[str, Any] = Field(
        default_factory=dict,
        description="Effective ranking configuration (RRF k, weights, signals).",
    )
    failed_components: list[str] = Field(default_factory=list)
    component_status: dict[str, str] = Field(default_factory=dict)
    partial: bool = False
    notices: list[str] = Field(default_factory=list)


class HybridSearchAdminResponse(BaseModel):
    """Combined admin payload: the fused result plus its diagnostics."""

    results: HybridSearchResponse
    diagnostics: HybridSearchDiagnostics


class HybridIndexStatusResponse(BaseModel):
    """Administrative snapshot of hybrid retrieval index health and configuration."""

    enabled: bool
    bm25_enabled: bool
    bm25_documents: int
    semantic_enabled: bool
    semantic_documents: int
    ranking_config: dict[str, Any] = Field(default_factory=dict)


class HybridReindexRequest(BaseModel):
    """Request body for rebuilding the keyword (BM25) index."""

    limit: int | None = Field(
        default=None,
        ge=1,
        le=100000,
        description="Optional cap on the number of trials indexed in this run.",
    )


class HybridReindexResponse(BaseModel):
    """Outcome of a keyword (BM25) index rebuild."""

    trials_indexed: int
    documents_indexed: int
