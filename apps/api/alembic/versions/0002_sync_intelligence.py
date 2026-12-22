"""Add registry provenance, change history, site verification, and sync trigger.

Revision ID: 0002_sync_intelligence
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_sync_intelligence"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    # Distinguish how a sync run was initiated (manual / scheduled / CLI).
    op.add_column(
        "sync_runs",
        sa.Column(
            "trigger",
            sa.String(length=20),
            nullable=False,
            server_default="MANUAL",
        ),
    )

    # Truthful "last successful ingestion" timestamp, distinct from last_fetched_at
    # (which advances on every check, even when the record is unchanged).
    op.add_column(
        "trials",
        sa.Column(
            "last_ingested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "trial_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("registry_code", sa.String(length=50), nullable=False),
        sa.Column("registry_id", sa.String(length=64), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("source_last_updated_date", sa.Date(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["registry_code"], ["registry_sources.code"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "registry_code", "registry_id", name="uq_trial_sources_registry_identity"
        ),
    )
    op.create_index("ix_trial_sources_trial_id", "trial_sources", ["trial_id"])
    op.create_index("ix_trial_sources_registry_code", "trial_sources", ["registry_code"])
    op.create_index("ix_trial_sources_registry_id", "trial_sources", ["registry_id"])

    op.create_table(
        "trial_change_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("sync_run_id", sa.String(length=36), nullable=True),
        sa.Column("field_name", sa.String(length=64), nullable=False),
        sa.Column("change_type", sa.String(length=20), nullable=False),
        sa.Column("previous_value", JSONType, nullable=True),
        sa.Column("new_value", JSONType, nullable=True),
        sa.Column("registry_last_updated_date", sa.Date(), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sync_run_id"], ["sync_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trial_change_history_trial_id", "trial_change_history", ["trial_id"])
    op.create_index("ix_trial_change_history_field_name", "trial_change_history", ["field_name"])
    op.create_index("ix_trial_change_history_detected_at", "trial_change_history", ["detected_at"])

    op.create_table(
        "trial_site_verification",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("trial_location_id", sa.String(length=36), nullable=True),
        sa.Column("previous_availability_status", sa.String(length=32), nullable=True),
        sa.Column(
            "new_availability_status",
            sa.String(length=32),
            nullable=False,
            server_default="UNVERIFIED",
        ),
        sa.Column("verification_method", sa.String(length=64), nullable=False),
        sa.Column("verification_source", sa.String(length=512), nullable=True),
        sa.Column("verified_by", sa.String(length=160), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trial_location_id"], ["trial_locations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trial_site_verification_trial_id", "trial_site_verification", ["trial_id"])
    op.create_index(
        "ix_trial_site_verification_location_id",
        "trial_site_verification",
        ["trial_location_id"],
    )
    op.create_index(
        "ix_trial_site_verification_verified_at", "trial_site_verification", ["verified_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_trial_site_verification_verified_at", table_name="trial_site_verification")
    op.drop_index("ix_trial_site_verification_location_id", table_name="trial_site_verification")
    op.drop_index("ix_trial_site_verification_trial_id", table_name="trial_site_verification")
    op.drop_table("trial_site_verification")

    op.drop_index("ix_trial_change_history_detected_at", table_name="trial_change_history")
    op.drop_index("ix_trial_change_history_field_name", table_name="trial_change_history")
    op.drop_index("ix_trial_change_history_trial_id", table_name="trial_change_history")
    op.drop_table("trial_change_history")

    op.drop_index("ix_trial_sources_registry_id", table_name="trial_sources")
    op.drop_index("ix_trial_sources_registry_code", table_name="trial_sources")
    op.drop_index("ix_trial_sources_trial_id", table_name="trial_sources")
    op.drop_table("trial_sources")

    op.drop_column("trials", "last_ingested_at")
    op.drop_column("sync_runs", "trigger")
