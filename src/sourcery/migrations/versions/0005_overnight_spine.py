"""Add the M2A source feed and durable job queue."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0005_overnight_spine"
down_revision = "0004_edge_review"
branch_labels = None
depends_on = None


metadata = sa.MetaData()
# Parent-table stubs resolve foreign keys without importing mutable ORM metadata.
sa.Table("cases", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("sources", metadata, sa.Column("id", sa.String(64), primary_key=True))
source_feeds = sa.Table(
    "source_feeds", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("source_id", sa.String(64), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, unique=True, index=True),
    sa.Column("connector", sa.String(80), nullable=False),
    sa.Column("configuration", JSONB, nullable=False),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    sa.Column("poll_interval_seconds", sa.Integer(), nullable=False),
    sa.Column("next_poll_at", sa.DateTime(timezone=True), nullable=False, index=True),
    sa.Column("last_polled_at", sa.DateTime(timezone=True)),
    sa.Column("last_succeeded_at", sa.DateTime(timezone=True)),
    sa.Column("last_error", sa.Text()),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
)
jobs = sa.Table(
    "jobs", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), index=True),
    sa.Column("source_id", sa.String(64), sa.ForeignKey("sources.id", ondelete="CASCADE"), index=True),
    sa.Column("kind", sa.String(80), nullable=False),
    sa.Column("idempotency_key", sa.String(500), nullable=False, unique=True),
    sa.Column("payload", JSONB, nullable=False),
    sa.Column("state", sa.String(40), nullable=False),
    sa.Column("priority", sa.Integer(), nullable=False),
    sa.Column("attempts", sa.Integer(), nullable=False),
    sa.Column("max_attempts", sa.Integer(), nullable=False),
    sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("leased_at", sa.DateTime(timezone=True)),
    sa.Column("leased_until", sa.DateTime(timezone=True), index=True),
    sa.Column("lease_owner", sa.String(200)),
    sa.Column("last_error", sa.Text()),
    sa.Column("result", JSONB, nullable=False),
    sa.Column("completed_at", sa.DateTime(timezone=True)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("state IN ('queued', 'leased', 'succeeded', 'failed')", name="ck_jobs_state"),
    sa.CheckConstraint("attempts >= 0 AND max_attempts > 0", name="ck_jobs_attempts"),
    sa.Index("ix_jobs_claim", "state", "available_at", "priority", "created_at"),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (source_feeds, jobs):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (jobs, source_feeds):
        table.drop(bind=bind, checkfirst=True)
