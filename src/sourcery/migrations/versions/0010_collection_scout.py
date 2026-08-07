"""Add approval-gated M4 source Scout records."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0010_collection_scout"
down_revision = "0009_case_compounds"
branch_labels = None
depends_on = None


metadata = sa.MetaData()
sa.Table("cases", metadata, sa.Column("id", sa.String(64), primary_key=True))
source_scout_watches = sa.Table(
    "source_scout_watches", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("connector", sa.String(80), nullable=False),
    sa.Column("configuration", JSONB, nullable=False),
    sa.Column("fingerprint", sa.String(64), nullable=False),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    sa.Column("poll_interval_seconds", sa.Integer(), nullable=False),
    sa.Column("next_poll_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("last_polled_at", sa.DateTime(timezone=True)),
    sa.Column("last_succeeded_at", sa.DateTime(timezone=True)),
    sa.Column("last_error", sa.Text()),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("fingerprint"),
    sa.Index("ix_source_scout_watches_due", "enabled", "next_poll_at"),
)
collection_proposals = sa.Table(
    "collection_proposals", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("watch_id", sa.String(64), sa.ForeignKey("source_scout_watches.id", ondelete="SET NULL"), index=True),
    sa.Column("connector", sa.String(80), nullable=False),
    sa.Column("fingerprint", sa.String(64), nullable=False),
    sa.Column("case_spec", JSONB, nullable=False),
    sa.Column("source_spec", JSONB, nullable=False),
    sa.Column("feed_spec", JSONB, nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("discovery_receipt", JSONB, nullable=False),
    sa.Column("state", sa.String(40), nullable=False),
    sa.Column("reviewer", sa.String(200)),
    sa.Column("decision_note", sa.Text()),
    sa.Column("decided_at", sa.DateTime(timezone=True)),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="RESTRICT"), unique=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("fingerprint"),
    sa.CheckConstraint("state IN ('pending', 'accepted', 'rejected')", name="ck_collection_proposals_state"),
    sa.Index("ix_collection_proposals_state", "state"),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (source_scout_watches, collection_proposals):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (collection_proposals, source_scout_watches):
        table.drop(bind=bind, checkfirst=True)
