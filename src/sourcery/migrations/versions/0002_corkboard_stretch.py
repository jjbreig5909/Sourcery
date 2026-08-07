"""Add the skeletal Corkboard state."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0002_corkboard_stretch"
down_revision = "0001_m0_schema"
branch_labels = None
depends_on = None


# Snapshot of the tables introduced with the Corkboard stretch.
metadata = sa.MetaData()
# Parent-table stubs resolve foreign keys without importing mutable ORM metadata.
sa.Table("cases", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("pages", metadata, sa.Column("id", sa.String(64), primary_key=True))
entities = sa.Table(
    "entities", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("normalized_name", sa.String(300), nullable=False),
    sa.Column("entity_type", sa.String(80), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("case_id", "normalized_name", "entity_type"),
)
corkboards = sa.Table(
    "corkboards", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("purpose", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("case_id", "name"),
)
corkboard_cards = sa.Table(
    "corkboard_cards", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("corkboard_id", sa.String(64), sa.ForeignKey("corkboards.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("card_type", sa.String(40), nullable=False),
    sa.Column("page_id", sa.String(64), sa.ForeignKey("pages.id", ondelete="CASCADE"), index=True),
    sa.Column("entity_id", sa.String(64), sa.ForeignKey("entities.id", ondelete="CASCADE"), index=True),
    sa.Column("note", sa.Text(), nullable=False),
    sa.Column("x", sa.Integer(), nullable=False),
    sa.Column("y", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        "(page_id IS NOT NULL AND entity_id IS NULL) OR (page_id IS NULL AND entity_id IS NOT NULL)",
        name="ck_corkboard_cards_exactly_one_target",
    ),
)
corkboard_edges = sa.Table(
    "corkboard_edges", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("corkboard_id", sa.String(64), sa.ForeignKey("corkboards.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("source_card_id", sa.String(64), sa.ForeignKey("corkboard_cards.id", ondelete="CASCADE"), nullable=False),
    sa.Column("target_card_id", sa.String(64), sa.ForeignKey("corkboard_cards.id", ondelete="CASCADE"), nullable=False),
    sa.Column("relationship", sa.Text(), nullable=False),
    sa.Column("status", sa.String(40), nullable=False),
    sa.Column("style", sa.String(40), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
thread_pulls = sa.Table(
    "thread_pulls", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("corkboard_id", sa.String(64), sa.ForeignKey("corkboards.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("edge_id", sa.String(64), sa.ForeignKey("corkboard_edges.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("question", sa.Text(), nullable=False),
    sa.Column("queries", JSONB, nullable=False),
    sa.Column("result_limit", sa.Integer(), nullable=False),
    sa.Column("results", JSONB, nullable=False),
    sa.Column("result_page_ids", JSONB, nullable=False),
    sa.Column("status", sa.String(40), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (entities, corkboards, corkboard_cards, corkboard_edges, thread_pulls):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (thread_pulls, corkboard_edges, corkboard_cards, corkboards, entities):
        table.drop(bind=bind, checkfirst=True)
