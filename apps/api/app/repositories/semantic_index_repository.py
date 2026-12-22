"""Repository for semantic index records and indexing-run audit history."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.enums import IndexRecordStatus, IndexRunStatus, SyncTrigger
from app.models.semantic_index import SemanticIndexRun, TrialIndexRecord
from app.models.trial import Trial


class SemanticIndexRepository:
    """Persistence for vector-index state, keeping PostgreSQL as source of truth."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Indexing runs
    # ------------------------------------------------------------------
    def start_run(
        self,
        *,
        trigger: SyncTrigger = SyncTrigger.MANUAL,
        embedding_provider: str | None = None,
        embedding_model: str | None = None,
        embedding_model_version: str | None = None,
        embedding_dimension: int | None = None,
    ) -> SemanticIndexRun:
        run = SemanticIndexRun(
            trigger=trigger.value,
            status=IndexRunStatus.RUNNING.value,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_model_version=embedding_model_version,
            embedding_dimension=embedding_dimension,
            started_at=utc_now(),
        )
        self.session.add(run)
        self.session.flush()
        return run

    def complete_run(
        self,
        run: SemanticIndexRun,
        *,
        status: IndexRunStatus,
        error_message: str | None = None,
    ) -> SemanticIndexRun:
        run.status = status.value
        run.completed_at = utc_now()
        run.error_message = error_message[:2000] if error_message else None
        self.session.flush()
        return run

    def get_latest_run(self) -> SemanticIndexRun | None:
        stmt = select(SemanticIndexRun).order_by(SemanticIndexRun.started_at.desc()).limit(1)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_recent_runs(self, *, limit: int = 20) -> list[SemanticIndexRun]:
        stmt = select(SemanticIndexRun).order_by(SemanticIndexRun.started_at.desc()).limit(limit)
        return list(self.session.execute(stmt).scalars().all())

    # ------------------------------------------------------------------
    # Per-document records
    # ------------------------------------------------------------------
    def get_record(self, document_id: str) -> TrialIndexRecord | None:
        stmt = select(TrialIndexRecord).where(TrialIndexRecord.document_id == document_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def upsert_record(
        self,
        *,
        trial_id: str,
        document_id: str,
        document_variant: str,
        content_hash: str,
        embedding_provider: str,
        embedding_model: str,
        embedding_model_version: str | None,
        embedding_dimension: int,
        status: IndexRecordStatus,
        index_run_id: str | None = None,
        last_error: str | None = None,
    ) -> TrialIndexRecord:
        record = self.get_record(document_id)
        now = utc_now()
        if record is None:
            record = TrialIndexRecord(
                trial_id=trial_id,
                document_id=document_id,
                document_variant=document_variant,
                content_hash=content_hash,
                embedding_provider=embedding_provider,
                embedding_model=embedding_model,
                embedding_model_version=embedding_model_version,
                embedding_dimension=embedding_dimension,
                status=status.value,
                index_run_id=index_run_id,
            )
            self.session.add(record)
        else:
            record.content_hash = content_hash
            record.embedding_provider = embedding_provider
            record.embedding_model = embedding_model
            record.embedding_model_version = embedding_model_version
            record.embedding_dimension = embedding_dimension
            record.status = status.value
            record.index_run_id = index_run_id
        if status == IndexRecordStatus.INDEXED:
            record.indexed_at = now
            record.last_error = None
        else:
            record.last_error = last_error[:2000] if last_error else None
        self.session.flush()
        return record

    def list_records_for_trial(self, trial_id: str) -> list[TrialIndexRecord]:
        stmt = select(TrialIndexRecord).where(TrialIndexRecord.trial_id == trial_id)
        return list(self.session.execute(stmt).scalars().all())

    def list_all_document_ids(self) -> set[str]:
        stmt = select(TrialIndexRecord.document_id)
        return {str(document_id) for document_id in self.session.execute(stmt).scalars().all()}

    def delete_records(self, document_ids: list[str]) -> int:
        if not document_ids:
            return 0
        stmt = select(TrialIndexRecord).where(TrialIndexRecord.document_id.in_(document_ids))
        records = list(self.session.execute(stmt).scalars().all())
        for record in records:
            self.session.delete(record)
        self.session.flush()
        return len(records)

    def count_by_status(self) -> dict[str, int]:
        rows = self.session.execute(
            select(TrialIndexRecord.status, func.count(TrialIndexRecord.id)).group_by(
                TrialIndexRecord.status
            )
        ).all()
        return {str(status): int(count) for status, count in rows}

    # ------------------------------------------------------------------
    # Trials to index
    # ------------------------------------------------------------------
    def list_trials_for_indexing(self, *, limit: int | None = None) -> list[Trial]:
        stmt = select(Trial).options(selectinload(Trial.locations)).order_by(Trial.id.asc())
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self.session.execute(stmt).scalars().all())
