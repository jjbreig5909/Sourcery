"""Create the M0 evidence schema."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR


revision = "0001_m0_schema"
down_revision = None
branch_labels = None
depends_on = None


# This is intentionally the M0 schema snapshot, not sourcery.models.Base.
metadata = sa.MetaData()
cases = sa.Table(
    "cases", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("slug", sa.String(160), nullable=False, unique=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("purpose", sa.Text(), nullable=False),
    sa.Column("research_questions", JSONB, nullable=False),
    sa.Column("source_policy", JSONB, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
sources = sa.Table(
    "sources", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("publisher", sa.String(300), nullable=False),
    sa.Column("source_type", sa.String(80), nullable=False),
    sa.Column("source_page_url", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
captures = sa.Table(
    "captures", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("source_id", sa.String(64), sa.ForeignKey("sources.id", ondelete="SET NULL")),
    sa.Column("url", sa.Text(), nullable=False),
    sa.Column("referrer", sa.Text()),
    sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("completed_at", sa.DateTime(timezone=True)),
    sa.Column("http_status", sa.Integer()),
    sa.Column("response_metadata", JSONB, nullable=False),
    sa.Column("collector", sa.String(120), nullable=False),
    sa.Column("outcome", sa.String(40), nullable=False),
    sa.Column("error", sa.Text()),
)
assets = sa.Table(
    "assets", metadata,
    sa.Column("sha256", sa.String(64), primary_key=True),
    sa.Column("byte_size", sa.BigInteger(), nullable=False),
    sa.Column("media_type", sa.String(120), nullable=False),
    sa.Column("storage_path", sa.Text(), nullable=False, unique=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
documents = sa.Table(
    "documents", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("source_id", sa.String(64), sa.ForeignKey("sources.id", ondelete="SET NULL")),
    sa.Column("capture_id", sa.String(64), sa.ForeignKey("captures.id"), nullable=False, unique=True),
    sa.Column("asset_sha256", sa.String(64), sa.ForeignKey("assets.sha256"), nullable=False, index=True),
    sa.Column("title", sa.String(500), nullable=False),
    sa.Column("source_date", sa.Date()),
    sa.Column("status", sa.String(40), nullable=False),
    sa.Column("page_count", sa.Integer()),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
pages = sa.Table(
    "pages", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("page_number", sa.Integer(), nullable=False),
    sa.Column("source_label", sa.String(80), nullable=False),
    sa.Column("text", sa.Text(), nullable=False),
    sa.Column("extraction_status", sa.String(40), nullable=False),
    sa.Column("char_count", sa.Integer(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("document_id", "page_number"),
)
passages = sa.Table(
    "passages", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("page_id", sa.String(64), sa.ForeignKey("pages.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("ordinal", sa.Integer(), nullable=False),
    sa.Column("text", sa.Text(), nullable=False),
    sa.Column("search_vector", TSVECTOR, sa.Computed("to_tsvector('english', coalesce(text, ''))", persisted=True)),
    sa.UniqueConstraint("page_id", "ordinal"),
    sa.Index("ix_passages_search_vector", "search_vector", postgresql_using="gin"),
)
processing_runs = sa.Table(
    "processing_runs", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("tool", sa.String(120), nullable=False),
    sa.Column("version", sa.String(80), nullable=False),
    sa.Column("configuration", JSONB, nullable=False),
    sa.Column("outcome", sa.String(40), nullable=False),
    sa.Column("warnings", JSONB, nullable=False),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("completed_at", sa.DateTime(timezone=True)),
)
findings = sa.Table(
    "findings", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("title", sa.String(500), nullable=False),
    sa.Column("question", sa.Text(), nullable=False),
    sa.Column("status", sa.String(40), nullable=False),
    sa.Column("current_assessment", sa.Text(), nullable=False),
    sa.Column("content", sa.Text(), nullable=False),
    sa.Column("path", sa.Text(), nullable=False, unique=True),
    sa.Column("citations", JSONB, nullable=False),
    sa.Column("counterevidence", JSONB, nullable=False),
    sa.Column("coverage_limitations", sa.Text(), nullable=False),
    sa.Column("authoring_agent", sa.String(120), nullable=False),
    sa.Column("authoring_model", sa.String(160)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column(
        "search_vector",
        TSVECTOR,
        sa.Computed(
            "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(question, '') || ' ' || coalesce(content, ''))",
            persisted=True,
        ),
    ),
    sa.Index("ix_findings_search_vector", "search_vector", postgresql_using="gin"),
)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind(), checkfirst=True)
