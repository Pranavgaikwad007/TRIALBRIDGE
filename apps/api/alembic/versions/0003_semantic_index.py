"""Add semantic index tracking tables for vector retrieval.

Revision ID: 0003_semantic_index
Revises: 0002_sync_intelligence
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_semantic_index"
down_revision: str | Sequence[str] | None = "0002_sync_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trial_index_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=80), nullable=False),
        sa.Column("document_variant", sa.String(length=40), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding_provider", sa.String(length=40), nullable=False),
        sa.Column("embedding_model", sa.String(length=200), nullable=False),
        sa.Column("embedding_model_version", sa.String(length=120), nullable=True),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="INDEXED",
        ),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("index_run_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", name="uq_trial_index_records_document_id"),
    )
    op.create_index("ix_trial_index_records_trial_id", "trial_index_records", ["trial_id"])
    op.create_index("ix_trial_index_records_status", "trial_index_records", ["status"])
    op.create_index(
        "ix_trial_index_records_document_variant",
        "trial_index_records",
        ["document_variant"],
    )

    op.create_table(
        "semantic_index_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trigger", sa.String(length=20), nullable=False, server_default="MANUAL"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="RUNNING"),
        sa.Column("embedding_provider", sa.String(length=40), nullable=True),
        sa.Column("embedding_model", sa.String(length=200), nullable=True),
        sa.Column("embedding_model_version", sa.String(length=120), nullable=True),
        sa.Column("embedding_dimension", sa.Integer(), nullable=True),
        sa.Column("total_trials", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_documents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("indexed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stale_removed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_semantic_index_runs_started_at", "semantic_index_runs", ["started_at"])
    op.create_index("ix_semantic_index_runs_status", "semantic_index_runs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_semantic_index_runs_status", table_name="semantic_index_runs")
    op.drop_index("ix_semantic_index_runs_started_at", table_name="semantic_index_runs")
    op.drop_table("semantic_index_runs")

    op.drop_index("ix_trial_index_records_document_variant", table_name="trial_index_records")
    op.drop_index("ix_trial_index_records_status", table_name="trial_index_records")
    op.drop_index("ix_trial_index_records_trial_id", table_name="trial_index_records")
    op.drop_table("trial_index_records")
