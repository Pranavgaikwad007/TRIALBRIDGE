"""ORM models tracking the semantic (vector) index of normalized trials.

PostgreSQL remains the authoritative source of truth. These tables record which
trial documents have been embedded and stored in the vector store, so indexing is
idempotent, changes are re-indexed, and stale vectors can be reconciled. The
vector store itself is treated purely as a derived, rebuildable index.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, generate_uuid, utc_now
from app.models.enums import IndexRecordStatus, IndexRunStatus, SyncTrigger

if TYPE_CHECKING:
    from app.models.trial import Trial


class TrialIndexRecord(Base, TimestampMixin):
    """State of one indexed document variant for a single trial.

    Keyed uniquely by `document_id` (`"{trial_id}::{variant}"`), which makes
    vector upserts idempotent and prevents duplicate embeddings for the same
    (trial, variant) pair.
    """

    __tablename__ = "trial_index_records"
    __table_args__ = (
        Index("ix_trial_index_records_trial_id", "trial_id"),
        Index("ix_trial_index_records_status", "status"),
        Index("ix_trial_index_records_document_variant", "document_variant"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trial_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trials.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    document_variant: Mapped[str] = mapped_column(String(40), nullable=False)
    # Hash of the searchable document text, used to skip unchanged re-embeddings.
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    embedding_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(200), nullable=False)
    embedding_model_version: Mapped[str | None] = mapped_column(String(120), nullable=True)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20), default=IndexRecordStatus.INDEXED.value, nullable=False
    )
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    index_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    trial: Mapped[Trial] = relationship("Trial", back_populates="index_records")


class SemanticIndexRun(Base):
    """Audit record for one semantic indexing / re-indexing execution."""

    __tablename__ = "semantic_index_runs"
    __table_args__ = (
        Index("ix_semantic_index_runs_started_at", "started_at"),
        Index("ix_semantic_index_runs_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    trigger: Mapped[str] = mapped_column(
        String(20), default=SyncTrigger.MANUAL.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(40), default=IndexRunStatus.RUNNING.value, nullable=False
    )

    embedding_provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    embedding_model_version: Mapped[str | None] = mapped_column(String(120), nullable=True)
    embedding_dimension: Mapped[int | None] = mapped_column(Integer, nullable=True)

    total_trials: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_documents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    indexed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stale_removed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
