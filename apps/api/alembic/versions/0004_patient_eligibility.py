"""Add patient profiles, structured eligibility criteria, and evaluations.

Revision ID: 0004_patient_eligibility
Revises: 0003_semantic_index
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_patient_eligibility"
down_revision: str | Sequence[str] | None = "0003_semantic_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "patient_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("external_ref", sa.String(length=160), nullable=True),
        sa.Column("display_label", sa.String(length=200), nullable=True),
        sa.Column("age_years", sa.Integer(), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("sex", sa.String(length=32), nullable=True),
        sa.Column("country", sa.String(length=160), nullable=True),
        sa.Column("city", sa.String(length=160), nullable=True),
        sa.Column("region", sa.String(length=160), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False, server_default="SYNTHETIC"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patient_profiles_external_ref", "patient_profiles", ["external_ref"])
    op.create_index("ix_patient_profiles_created_at", "patient_profiles", ["created_at"])

    op.create_table(
        "patient_medical_facts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("patient_profile_id", sa.String(length=36), nullable=False),
        sa.Column("fact_type", sa.String(length=40), nullable=False),
        sa.Column("code", sa.String(length=255), nullable=True),
        sa.Column("display", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="UNKNOWN"),
        sa.Column("value_numeric", sa.Float(), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("unit_normalized", sa.String(length=40), nullable=True),
        sa.Column("onset_date", sa.Date(), nullable=True),
        sa.Column("duration_days", sa.Integer(), nullable=True),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("source_detail", sa.String(length=512), nullable=True),
        sa.Column("confidence", sa.String(length=20), nullable=False, server_default="UNKNOWN"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fact_hash", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_profile_id"], ["patient_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "patient_profile_id", "fact_hash", name="uq_patient_fact_identity"
        ),
    )
    op.create_index(
        "ix_patient_medical_facts_profile_id", "patient_medical_facts", ["patient_profile_id"]
    )
    op.create_index("ix_patient_medical_facts_type", "patient_medical_facts", ["fact_type"])
    op.create_index("ix_patient_medical_facts_code", "patient_medical_facts", ["code"])

    op.create_table(
        "trial_eligibility_criteria",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("registry_source", sa.String(length=50), nullable=False),
        sa.Column("registry_id", sa.String(length=64), nullable=False),
        sa.Column("criterion_id", sa.String(length=40), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("normalized_description", sa.Text(), nullable=True),
        sa.Column("operator", sa.String(length=32), nullable=False, server_default="UNKNOWN"),
        sa.Column("value_min", sa.Float(), nullable=True),
        sa.Column("value_max", sa.Float(), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("unit_normalized", sa.String(length=40), nullable=True),
        sa.Column("temporal_condition", sa.String(length=200), nullable=True),
        sa.Column("entities", JSONType, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("extraction_method", sa.String(length=20), nullable=False),
        sa.Column("requires_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("evidence_ref", JSONType, nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("extraction_version", sa.String(length=20), nullable=False),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "trial_id", "criterion_id", name="uq_trial_eligibility_criteria_identity"
        ),
    )
    op.create_index(
        "ix_trial_eligibility_criteria_trial_id", "trial_eligibility_criteria", ["trial_id"]
    )
    op.create_index(
        "ix_trial_eligibility_criteria_category", "trial_eligibility_criteria", ["category"]
    )
    op.create_index(
        "ix_trial_eligibility_criteria_classification",
        "trial_eligibility_criteria",
        ["classification"],
    )

    op.create_table(
        "eligibility_evaluations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("patient_profile_id", sa.String(length=36), nullable=False),
        sa.Column("trial_id", sa.String(length=36), nullable=False),
        sa.Column("registry_source", sa.String(length=50), nullable=False),
        sa.Column("registry_id", sa.String(length=64), nullable=False),
        sa.Column("evaluation_version", sa.String(length=20), nullable=False),
        sa.Column("patient_profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("search_query", sa.Text(), nullable=True),
        sa.Column("retrieval_context", JSONType, nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="COMPLETED"),
        sa.Column("total_inclusion", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_exclusion", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("match_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("does_not_match_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unknown_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_message", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["patient_profile_id"], ["patient_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_eligibility_evaluations_profile_id", "eligibility_evaluations", ["patient_profile_id"]
    )
    op.create_index("ix_eligibility_evaluations_trial_id", "eligibility_evaluations", ["trial_id"])
    op.create_index(
        "ix_eligibility_evaluations_evaluated_at", "eligibility_evaluations", ["evaluated_at"]
    )

    op.create_table(
        "eligibility_criterion_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_id", sa.String(length=36), nullable=False),
        sa.Column("trial_eligibility_criterion_id", sa.String(length=36), nullable=True),
        sa.Column("criterion_id", sa.String(length=40), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("normalized_description", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("method", sa.String(length=30), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("comparison", JSONType, nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["evaluation_id"], ["eligibility_evaluations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["trial_eligibility_criterion_id"],
            ["trial_eligibility_criteria.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_eligibility_criterion_results_evaluation_id",
        "eligibility_criterion_results",
        ["evaluation_id"],
    )
    op.create_index(
        "ix_eligibility_criterion_results_outcome", "eligibility_criterion_results", ["outcome"]
    )

    op.create_table(
        "eligibility_evidence",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("criterion_result_id", sa.String(length=36), nullable=False),
        sa.Column("patient_medical_fact_id", sa.String(length=36), nullable=True),
        sa.Column("evidence_type", sa.String(length=30), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["criterion_result_id"], ["eligibility_criterion_results.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["patient_medical_fact_id"], ["patient_medical_facts.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_eligibility_evidence_criterion_result_id",
        "eligibility_evidence",
        ["criterion_result_id"],
    )
    op.create_index(
        "ix_eligibility_evidence_fact_id", "eligibility_evidence", ["patient_medical_fact_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_eligibility_evidence_fact_id", table_name="eligibility_evidence")
    op.drop_index(
        "ix_eligibility_evidence_criterion_result_id", table_name="eligibility_evidence"
    )
    op.drop_table("eligibility_evidence")

    op.drop_index(
        "ix_eligibility_criterion_results_outcome", table_name="eligibility_criterion_results"
    )
    op.drop_index(
        "ix_eligibility_criterion_results_evaluation_id",
        table_name="eligibility_criterion_results",
    )
    op.drop_table("eligibility_criterion_results")

    op.drop_index(
        "ix_eligibility_evaluations_evaluated_at", table_name="eligibility_evaluations"
    )
    op.drop_index("ix_eligibility_evaluations_trial_id", table_name="eligibility_evaluations")
    op.drop_index("ix_eligibility_evaluations_profile_id", table_name="eligibility_evaluations")
    op.drop_table("eligibility_evaluations")

    op.drop_index(
        "ix_trial_eligibility_criteria_classification", table_name="trial_eligibility_criteria"
    )
    op.drop_index(
        "ix_trial_eligibility_criteria_category", table_name="trial_eligibility_criteria"
    )
    op.drop_index(
        "ix_trial_eligibility_criteria_trial_id", table_name="trial_eligibility_criteria"
    )
    op.drop_table("trial_eligibility_criteria")

    op.drop_index("ix_patient_medical_facts_code", table_name="patient_medical_facts")
    op.drop_index("ix_patient_medical_facts_type", table_name="patient_medical_facts")
    op.drop_index("ix_patient_medical_facts_profile_id", table_name="patient_medical_facts")
    op.drop_table("patient_medical_facts")

    op.drop_index("ix_patient_profiles_created_at", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_external_ref", table_name="patient_profiles")
    op.drop_table("patient_profiles")
