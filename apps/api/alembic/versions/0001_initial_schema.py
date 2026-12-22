"""Initial TrialBridge schema for registries, trials, locations, status history, and sync logs.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "registry_sources",
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=False),
        sa.Column("integration_status", sa.String(length=40), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )

    op.create_table(
        "trials",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("registry_source", sa.String(length=50), nullable=False),
        sa.Column("registry_id", sa.String(length=64), nullable=False),
        sa.Column("secondary_ids", JSONType, nullable=False),
        sa.Column("brief_title", sa.Text(), nullable=True),
        sa.Column("official_title", sa.Text(), nullable=False),
        sa.Column("brief_summary", sa.Text(), nullable=True),
        sa.Column("detailed_description", sa.Text(), nullable=True),
        sa.Column("conditions", JSONType, nullable=False),
        sa.Column("keywords", JSONType, nullable=False),
        sa.Column("interventions", JSONType, nullable=False),
        sa.Column("study_type", sa.String(length=64), nullable=True),
        sa.Column("study_phase", sa.String(length=64), nullable=True),
        sa.Column("phases", JSONType, nullable=False),
        sa.Column("recruitment_status", sa.String(length=40), nullable=False),
        sa.Column("raw_status", sa.String(length=64), nullable=True),
        sa.Column("why_stopped", sa.Text(), nullable=True),
        sa.Column("eligibility_criteria_raw", sa.Text(), nullable=True),
        sa.Column("inclusion_criteria", JSONType, nullable=False),
        sa.Column("exclusion_criteria", JSONType, nullable=False),
        sa.Column("sex", sa.String(length=32), nullable=True),
        sa.Column("minimum_age", sa.String(length=32), nullable=True),
        sa.Column("maximum_age", sa.String(length=32), nullable=True),
        sa.Column("healthy_volunteers", sa.Boolean(), nullable=True),
        sa.Column("std_ages", JSONType, nullable=False),
        sa.Column("enrollment_count", sa.Integer(), nullable=True),
        sa.Column("enrollment_type", sa.String(length=32), nullable=True),
        sa.Column("lead_sponsor_name", sa.String(length=512), nullable=True),
        sa.Column("lead_sponsor_class", sa.String(length=64), nullable=True),
        sa.Column("collaborators", JSONType, nullable=False),
        sa.Column("central_contacts", JSONType, nullable=False),
        sa.Column("overall_officials", JSONType, nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("start_date_raw", sa.String(length=32), nullable=True),
        sa.Column("start_date_type", sa.String(length=32), nullable=True),
        sa.Column("primary_completion_date", sa.Date(), nullable=True),
        sa.Column("primary_completion_date_raw", sa.String(length=32), nullable=True),
        sa.Column("primary_completion_date_type", sa.String(length=32), nullable=True),
        sa.Column("completion_date", sa.Date(), nullable=True),
        sa.Column("completion_date_raw", sa.String(length=32), nullable=True),
        sa.Column("completion_date_type", sa.String(length=32), nullable=True),
        sa.Column("registry_first_posted_date", sa.Date(), nullable=True),
        sa.Column("registry_last_updated_date", sa.Date(), nullable=True),
        sa.Column("registry_last_updated_raw", sa.String(length=32), nullable=True),
        sa.Column("registry_status_verified_date", sa.String(length=32), nullable=True),
        sa.Column("has_results", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("registry_url", sa.String(length=512), nullable=False),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("raw_payload", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registry_source", "registry_id", name="uq_trials_source_registry_id"),
    )
    op.create_index("ix_trials_registry_id", "trials", ["registry_id"])
    op.create_index("ix_trials_recruitment_status", "trials", ["recruitment_status"])
    op.create_index("ix_trials_study_phase", "trials", ["study_phase"])
    op.create_index("ix_trials_last_update_post_date", "trials", ["registry_last_updated_date"])

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("registry_code", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("query_params", JSONType, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("inserted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unchanged_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pages_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["registry_code"], ["registry_sources.code"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sync_runs_registry_code", "sync_runs", ["registry_code"])
    op.create_index("ix_sync_runs_started_at", "sync_runs", ["started_at"])

    op.create_table(
        "trial_locations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("facility_name", sa.String(length=512), nullable=True),
        sa.Column("city", sa.String(length=160), nullable=True),
        sa.Column("state", sa.String(length=160), nullable=True),
        sa.Column("postal_code", sa.String(length=64), nullable=True),
        sa.Column("country", sa.String(length=160), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("registry_site_status", sa.String(length=40), nullable=True),
        sa.Column(
            "hospital_availability_status",
            sa.String(length=32),
            nullable=False,
            server_default="UNVERIFIED",
        ),
        sa.Column("availability_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("contacts", JSONType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trial_locations_trial_id", "trial_locations", ["trial_id"])
    op.create_index("ix_trial_locations_country", "trial_locations", ["country"])
    op.create_index("ix_trial_locations_city", "trial_locations", ["city"])
    op.create_index(
        "ix_trial_locations_hospital_availability",
        "trial_locations",
        ["hospital_availability_status"],
    )

    op.create_table(
        "trial_status_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("previous_status", sa.String(length=40), nullable=True),
        sa.Column("new_status", sa.String(length=40), nullable=False),
        sa.Column("registry_last_updated_date", sa.Date(), nullable=True),
        sa.Column("sync_run_id", sa.String(length=36), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sync_run_id"], ["sync_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trial_status_history_trial_id", "trial_status_history", ["trial_id"])
    op.create_index("ix_trial_status_history_changed_at", "trial_status_history", ["changed_at"])

    op.create_table(
        "sync_failures",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("sync_run_id", sa.String(length=36), nullable=False),
        sa.Column("registry_id", sa.String(length=64), nullable=True),
        sa.Column("stage", sa.String(length=40), nullable=False),
        sa.Column("error_type", sa.String(length=120), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("raw_excerpt", JSONType, nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sync_run_id"], ["sync_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sync_failures_sync_run_id", "sync_failures", ["sync_run_id"])
    op.create_index("ix_sync_failures_registry_id", "sync_failures", ["registry_id"])


def downgrade() -> None:
    op.drop_index("ix_sync_failures_registry_id", table_name="sync_failures")
    op.drop_index("ix_sync_failures_sync_run_id", table_name="sync_failures")
    op.drop_table("sync_failures")

    op.drop_index("ix_trial_status_history_changed_at", table_name="trial_status_history")
    op.drop_index("ix_trial_status_history_trial_id", table_name="trial_status_history")
    op.drop_table("trial_status_history")

    op.drop_index("ix_trial_locations_hospital_availability", table_name="trial_locations")
    op.drop_index("ix_trial_locations_city", table_name="trial_locations")
    op.drop_index("ix_trial_locations_country", table_name="trial_locations")
    op.drop_index("ix_trial_locations_trial_id", table_name="trial_locations")
    op.drop_table("trial_locations")

    op.drop_index("ix_sync_runs_started_at", table_name="sync_runs")
    op.drop_index("ix_sync_runs_registry_code", table_name="sync_runs")
    op.drop_table("sync_runs")

    op.drop_index("ix_trials_last_update_post_date", table_name="trials")
    op.drop_index("ix_trials_study_phase", table_name="trials")
    op.drop_index("ix_trials_recruitment_status", table_name="trials")
    op.drop_index("ix_trials_registry_id", table_name="trials")
    op.drop_table("trials")

    op.drop_table("registry_sources")
