"""Add durable Thread Watch receipts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0008_thread_watch"
down_revision = "0007_selective_ocr"
branch_labels = None
depends_on = None


metadata = sa.MetaData()
# Parent-table stubs resolve foreign keys without importing mutable ORM metadata.
sa.Table("corkboard_edges", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("documents", metadata, sa.Column("id", sa.String(64), primary_key=True))
thread_watches = sa.Table(
    "thread_watches", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("edge_id", sa.String(64), sa.ForeignKey("corkboard_edges.id", ondelete="CASCADE"), nullable=False),
    sa.Column("description", sa.Text(), nullable=False),
    sa.Column("queries", JSONB, nullable=False),
    sa.Column("result_limit", sa.Integer(), nullable=False),
    sa.Column("enabled", sa.Boolean(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("edge_id"),
    sa.CheckConstraint("result_limit BETWEEN 1 AND 20", name="ck_thread_watches_result_limit"),
)
thread_watch_runs = sa.Table(
    "thread_watch_runs", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("watch_id", sa.String(64), sa.ForeignKey("thread_watches.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("results", JSONB, nullable=False),
    sa.Column("result_page_ids", JSONB, nullable=False),
    sa.Column("failure", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
    sa.Column("outcome", sa.String(40), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("watch_id", "document_id", name="uq_thread_watch_runs_watch_document"),
    sa.CheckConstraint("outcome IN ('no_new_evidence', 'candidate_evidence', 'failed')", name="ck_thread_watch_runs_outcome"),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (thread_watches, thread_watch_runs):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (thread_watch_runs, thread_watches):
        table.drop(bind=bind, checkfirst=True)
