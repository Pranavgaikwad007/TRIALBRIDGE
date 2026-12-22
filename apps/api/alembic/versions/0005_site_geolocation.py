"""Add geolocation, geocoding provenance and site verification to trial_locations.

Revision ID: 0005_site_geolocation
Revises: 0004_patient_eligibility
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_site_geolocation"
down_revision: str | Sequence[str] | None = "0004_patient_eligibility"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

# Columns added to trial_locations. Each tuple is (name, Column) and is used for
# both the upgrade (add) and downgrade (drop) so the two stay in lock-step.
_NEW_COLUMNS = [
    ("site_key", sa.Column("site_key", sa.String(length=64), nullable=True)),
    (
        "address_lines",
        sa.Column("address_lines", JSONType, nullable=False, server_default=sa.text("'[]'")),
    ),
    ("registry_source", sa.Column("registry_source", sa.String(length=50), nullable=True)),
    ("source_url", sa.Column("source_url", sa.String(length=512), nullable=True)),
    (
        "registry_last_updated_date",
        sa.Column("registry_last_updated_date", sa.Date(), nullable=True),
    ),
    (
        "verification_status",
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=False,
            server_default="UNVERIFIED",
        ),
    ),
    ("verification_method", sa.Column("verification_method", sa.String(length=64), nullable=True)),
    (
        "verification_source",
        sa.Column("verification_source", sa.String(length=512), nullable=True),
    ),
    ("verified_at", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True)),
    (
        "geocode_status",
        sa.Column(
            "geocode_status", sa.String(length=20), nullable=False, server_default="PENDING"
        ),
    ),
    ("geocode_source", sa.Column("geocode_source", sa.String(length=64), nullable=True)),
    ("geocoded_at", sa.Column("geocoded_at", sa.DateTime(timezone=True), nullable=True)),
    ("geocode_query", sa.Column("geocode_query", sa.String(length=512), nullable=True)),
    ("geocode_confidence", sa.Column("geocode_confidence", sa.Float(), nullable=True)),
]


def upgrade() -> None:
    # batch_alter_table keeps the migration portable: it issues plain ALTERs on
    # PostgreSQL and performs a table copy on SQLite (which does not support
    # ADD CONSTRAINT).
    with op.batch_alter_table("trial_locations") as batch:
        for _, column in _NEW_COLUMNS:
            batch.add_column(column)
        batch.create_unique_constraint(
            "uq_trial_location_site_key", ["trial_id", "site_key"]
        )
        batch.create_index("ix_trial_locations_state", ["state"])
        batch.create_index("ix_trial_locations_verification_status", ["verification_status"])

    # Backfill pre-existing rows so the new unique constraint is satisfiable.
    # Using the (globally unique) row id guarantees no collision for trials that
    # already had several locations; the next sync rewrites these rows with the
    # computed normalized site key.
    op.execute(
        "UPDATE trial_locations SET site_key = id WHERE site_key IS NULL OR site_key = ''"
    )

    # Shared geocoding result cache. Failure/unavailable outcomes are cached too
    # so a known-bad address is not repeatedly re-sent to a provider.
    op.create_table(
        "geocode_cache",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("query_hash", sa.String(length=64), nullable=False),
        sa.Column("normalized_query", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_geocode_cache_query_hash", "geocode_cache", ["query_hash"], unique=True)
    op.create_index("ix_geocode_cache_status", "geocode_cache", ["status"])


def downgrade() -> None:
    op.drop_index("ix_geocode_cache_status", table_name="geocode_cache")
    op.drop_index("ix_geocode_cache_query_hash", table_name="geocode_cache")
    op.drop_table("geocode_cache")
    with op.batch_alter_table("trial_locations") as batch:
        batch.drop_index("ix_trial_locations_verification_status")
        batch.drop_index("ix_trial_locations_state")
        batch.drop_constraint("uq_trial_location_site_key", type_="unique")
        for name, _ in reversed(_NEW_COLUMNS):
            batch.drop_column(name)
