"""Phase 19: Distributed operations, persistent incidents, alerts, and worker tracking.

Revision ID: 0008_distributed_operations
Revises: 0007_research_network
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_distributed_operations"
down_revision = "0007_research_network"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "operational_incidents",
        sa.Column("incident_id", sa.String(36), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("affected_service", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="OPEN"),
        sa.Column("assigned_operator", sa.String(160), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("incident_id"),
    )
    op.create_index("ix_op_incidents_status", "operational_incidents", ["status"])
    op.create_index("ix_op_incidents_severity", "operational_incidents", ["severity"])
    op.create_index("ix_op_incidents_service", "operational_incidents", ["affected_service"])
    op.create_index("ix_op_incidents_detected_at", "operational_incidents", ["detected_at"])

    op.create_table(
        "operational_incident_events",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("incident_id", sa.String(36), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=True),
        sa.Column("previous_status", sa.String(32), nullable=True),
        sa.Column("new_status", sa.String(32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["incident_id"], ["operational_incidents.incident_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_op_inc_events_incident_id", "operational_incident_events", ["incident_id"])
    op.create_index("ix_op_inc_events_created_at", "operational_incident_events", ["created_at"])

    op.create_table(
        "operational_alert_states",
        sa.Column("alert_key", sa.String(160), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("affected_service", sa.String(100), nullable=False),
        sa.Column("summary", sa.String(300), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("cooldown_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("alert_key"),
    )
    op.create_index("ix_op_alerts_active", "operational_alert_states", ["is_active"])
    op.create_index("ix_op_alerts_service", "operational_alert_states", ["affected_service"])

    op.create_table(
        "worker_heartbeats",
        sa.Column("worker_id", sa.String(120), nullable=False),
        sa.Column("service_name", sa.String(100), nullable=False),
        sa.Column("hostname", sa.String(160), nullable=True),
        sa.Column("worker_version", sa.String(40), nullable=False),
        sa.Column("scheduler_running", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("current_job", sa.String(120), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_successful_job_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("worker_id"),
    )
    op.create_index("ix_worker_hb_last_heartbeat", "worker_heartbeats", ["last_heartbeat_at"])

    op.create_table(
        "worker_job_executions",
        sa.Column("job_id", sa.String(36), nullable=False),
        sa.Column("job_type", sa.String(80), nullable=False),
        sa.Column("worker_id", sa.String(120), nullable=False),
        sa.Column("affected_registry", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="RUNNING"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("error_category", sa.String(80), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("job_id"),
    )
    op.create_index("ix_worker_jobs_worker_id", "worker_job_executions", ["worker_id"])
    op.create_index("ix_worker_jobs_started_at", "worker_job_executions", ["started_at"])
    op.create_index("ix_worker_jobs_status", "worker_job_executions", ["status"])


def downgrade() -> None:
    op.drop_table("worker_job_executions")
    op.drop_table("worker_heartbeats")
    op.drop_table("operational_alert_states")
    op.drop_table("operational_incident_events")
    op.drop_table("operational_incidents")
