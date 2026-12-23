"""Phase 13: Clinical Research Network — institutions, staff, sites, enquiries.

Revision ID: 0007_research_network
Revises: 0006_auth_privacy_security
Create Date: 2026-12-23

New tables:
  institutions
  institution_verification_history
  institution_memberships
  institution_invitations
  institution_sites
  site_availability_history
  patient_enquiries
  enquiry_messages
  enquiry_status_history
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_research_network"
down_revision = "0006_auth_privacy_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # institutions
    # ------------------------------------------------------------------
    op.create_table(
        "institutions",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("owner_user_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(512), nullable=False),
        sa.Column("institution_type", sa.String(60), nullable=False, server_default="HOSPITAL"),
        sa.Column("address_line1", sa.String(512), nullable=True),
        sa.Column("address_line2", sa.String(512), nullable=True),
        sa.Column("city", sa.String(160), nullable=False),
        sa.Column("state", sa.String(160), nullable=True),
        sa.Column("country", sa.String(160), nullable=False),
        sa.Column("postal_code", sa.String(64), nullable=True),
        sa.Column("website", sa.String(512), nullable=True),
        sa.Column("contact_email", sa.String(320), nullable=True),
        sa.Column("contact_phone", sa.String(80), nullable=True),
        sa.Column("registration_number", sa.String(200), nullable=True),
        sa.Column("accreditation_body", sa.String(200), nullable=True),
        sa.Column("verification_documents", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column(
            "verification_status",
            sa.String(40),
            nullable=False,
            server_default="PENDING_VERIFICATION",
        ),
        sa.Column("verified_by_user_id", sa.String(36), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_note", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institutions_verification_status", "institutions", ["verification_status"])
    op.create_index("ix_institutions_owner_user_id", "institutions", ["owner_user_id"])
    op.create_index("ix_institutions_type", "institutions", ["institution_type"])

    # ------------------------------------------------------------------
    # institution_verification_history
    # ------------------------------------------------------------------
    op.create_table(
        "institution_verification_history",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("previous_status", sa.String(40), nullable=True),
        sa.Column("new_status", sa.String(40), nullable=False),
        sa.Column("changed_by_user_id", sa.String(36), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_inst_verification_hist_institution_id",
        "institution_verification_history",
        ["institution_id"],
    )
    op.create_index(
        "ix_inst_verification_hist_created_at",
        "institution_verification_history",
        ["created_at"],
    )

    # ------------------------------------------------------------------
    # institution_memberships
    # ------------------------------------------------------------------
    op.create_table(
        "institution_memberships",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("role", sa.String(60), nullable=False, server_default="SITE_STAFF"),
        sa.Column("status", sa.String(40), nullable=False, server_default="ACTIVE"),
        sa.Column("invited_by_user_id", sa.String(36), nullable=True),
        sa.Column("revoked_by_user_id", sa.String(36), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "institution_id", "user_id", name="uq_institution_membership_user"
        ),
    )
    op.create_index(
        "ix_institution_memberships_user_id", "institution_memberships", ["user_id"]
    )
    op.create_index(
        "ix_institution_memberships_status", "institution_memberships", ["status"]
    )
    op.create_index(
        "ix_institution_memberships_role", "institution_memberships", ["role"]
    )

    # ------------------------------------------------------------------
    # institution_invitations
    # ------------------------------------------------------------------
    op.create_table(
        "institution_invitations",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("invited_by_user_id", sa.String(36), nullable=False),
        sa.Column("invited_email", sa.String(320), nullable=False),
        sa.Column("role", sa.String(60), nullable=False, server_default="SITE_STAFF"),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="INVITED"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_by_user_id", sa.String(36), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_institution_invitation_token"),
    )
    op.create_index(
        "ix_institution_invitations_institution_id",
        "institution_invitations",
        ["institution_id"],
    )
    op.create_index(
        "ix_institution_invitations_invited_email",
        "institution_invitations",
        ["invited_email"],
    )
    op.create_index(
        "ix_institution_invitations_status", "institution_invitations", ["status"]
    )

    # ------------------------------------------------------------------
    # institution_sites
    # ------------------------------------------------------------------
    op.create_table(
        "institution_sites",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("trial_location_id", sa.String(36), nullable=True),
        sa.Column("trial_id", sa.String(36), nullable=True),
        sa.Column("site_name", sa.String(512), nullable=False),
        sa.Column("department", sa.String(256), nullable=True),
        sa.Column("contact_name", sa.String(256), nullable=True),
        sa.Column("contact_email", sa.String(320), nullable=True),
        sa.Column("contact_phone", sa.String(80), nullable=True),
        sa.Column("contact_notes", sa.Text(), nullable=True),
        sa.Column(
            "availability_status",
            sa.String(40),
            nullable=False,
            server_default="UNVERIFIED",
        ),
        sa.Column(
            "availability_last_confirmed_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column(
            "availability_last_confirmed_by_user_id", sa.String(36), nullable=True
        ),
        sa.Column("availability_stale", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["trial_location_id"],
            ["trial_locations.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_institution_sites_institution_id", "institution_sites", ["institution_id"]
    )
    op.create_index(
        "ix_institution_sites_trial_location_id",
        "institution_sites",
        ["trial_location_id"],
    )
    op.create_index(
        "ix_institution_sites_availability_status",
        "institution_sites",
        ["availability_status"],
    )

    # ------------------------------------------------------------------
    # site_availability_history
    # ------------------------------------------------------------------
    op.create_table(
        "site_availability_history",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("previous_status", sa.String(40), nullable=True),
        sa.Column("new_status", sa.String(40), nullable=False),
        sa.Column("updated_by_user_id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("verification_source", sa.String(512), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["site_id"], ["institution_sites.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_site_availability_history_site_id", "site_availability_history", ["site_id"]
    )
    op.create_index(
        "ix_site_availability_history_created_at",
        "site_availability_history",
        ["created_at"],
    )

    # ------------------------------------------------------------------
    # patient_enquiries
    # ------------------------------------------------------------------
    op.create_table(
        "patient_enquiries",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("patient_profile_id", sa.String(36), nullable=False),
        sa.Column("patient_user_id", sa.String(36), nullable=False),
        sa.Column("institution_id", sa.String(36), nullable=False),
        sa.Column("site_id", sa.String(36), nullable=False),
        sa.Column("trial_id", sa.String(36), nullable=True),
        sa.Column("status", sa.String(40), nullable=False, server_default="DRAFT"),
        sa.Column(
            "preferred_contact_method", sa.String(20), nullable=False, server_default="IN_APP"
        ),
        sa.Column("patient_message", sa.Text(), nullable=True),
        sa.Column("consent_given", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("consent_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_scope", sa.Text(), nullable=True),
        sa.Column("consent_purpose", sa.String(200), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["patient_profile_id"], ["patient_profiles.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["patient_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"], ["institutions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["site_id"], ["institution_sites.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_patient_enquiries_patient_profile_id",
        "patient_enquiries",
        ["patient_profile_id"],
    )
    op.create_index(
        "ix_patient_enquiries_institution_id", "patient_enquiries", ["institution_id"]
    )
    op.create_index("ix_patient_enquiries_site_id", "patient_enquiries", ["site_id"])
    op.create_index("ix_patient_enquiries_trial_id", "patient_enquiries", ["trial_id"])
    op.create_index("ix_patient_enquiries_status", "patient_enquiries", ["status"])
    op.create_index(
        "ix_patient_enquiries_submitted_at", "patient_enquiries", ["submitted_at"]
    )

    # ------------------------------------------------------------------
    # enquiry_messages
    # ------------------------------------------------------------------
    op.create_table(
        "enquiry_messages",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("enquiry_id", sa.String(36), nullable=False),
        sa.Column("sender_user_id", sa.String(36), nullable=False),
        sa.Column("sender_type", sa.String(20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "visible_to_patient", sa.Boolean(), nullable=False, server_default="1"
        ),
        sa.ForeignKeyConstraint(
            ["enquiry_id"], ["patient_enquiries.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_enquiry_messages_enquiry_id", "enquiry_messages", ["enquiry_id"]
    )
    op.create_index("ix_enquiry_messages_sent_at", "enquiry_messages", ["sent_at"])

    # ------------------------------------------------------------------
    # enquiry_status_history
    # ------------------------------------------------------------------
    op.create_table(
        "enquiry_status_history",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("enquiry_id", sa.String(36), nullable=False),
        sa.Column("previous_status", sa.String(40), nullable=True),
        sa.Column("new_status", sa.String(40), nullable=False),
        sa.Column("changed_by_user_id", sa.String(36), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["enquiry_id"], ["patient_enquiries.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_enquiry_status_history_enquiry_id",
        "enquiry_status_history",
        ["enquiry_id"],
    )
    op.create_index(
        "ix_enquiry_status_history_created_at",
        "enquiry_status_history",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_table("enquiry_status_history")
    op.drop_table("enquiry_messages")
    op.drop_table("patient_enquiries")
    op.drop_table("site_availability_history")
    op.drop_table("institution_sites")
    op.drop_table("institution_invitations")
    op.drop_table("institution_memberships")
    op.drop_table("institution_verification_history")
    op.drop_table("institutions")
