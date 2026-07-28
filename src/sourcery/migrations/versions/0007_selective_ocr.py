"""Add selective OCR page projection and lineage."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0007_selective_ocr"
down_revision = "0006_document_title_text"
branch_labels = None
depends_on = None


PAGE_QUALITY_CHECK = (
    "quality_status IN ("
    "'unclassified', 'native_searchable', 'blank', 'ocr_pending', "
    "'ocr_searchable', 'ocr_quarantined', 'ocr_failed'"
    ")"
)


def _column_names(bind, table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns(table_name)}


def _check_names(bind, table_name: str) -> set[str]:
    return {
        constraint["name"]
        for constraint in sa.inspect(bind).get_check_constraints(table_name)
        if constraint["name"]
    }


def _page_foreign_key_names(bind) -> set[str]:
    return {
        constraint["name"]
        for constraint in sa.inspect(bind).get_foreign_keys("processing_runs")
        if constraint["name"]
        and constraint["constrained_columns"] == ["page_id"]
        and constraint["referred_table"] == "pages"
    }


def _index_names(bind, table_name: str) -> set[str]:
    return {index["name"] for index in sa.inspect(bind).get_indexes(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    page_columns = _column_names(bind, "pages")

    if "quality_status" not in page_columns:
        if "extraction_status" not in page_columns:
            raise RuntimeError("pages must contain extraction_status before selective OCR migration")
        op.alter_column(
            "pages",
            "extraction_status",
            new_column_name="quality_status",
            existing_type=sa.String(length=40),
            existing_nullable=False,
        )
        page_columns.remove("extraction_status")
        page_columns.add("quality_status")

    if "native_text" not in page_columns:
        op.add_column(
            "pages",
            sa.Column("native_text", sa.Text(), server_default="", nullable=False),
        )
    if "ocr_text" not in page_columns:
        op.add_column("pages", sa.Column("ocr_text", sa.Text(), nullable=True))
    if "search_text_source" not in page_columns:
        op.add_column(
            "pages",
            sa.Column(
                "search_text_source",
                sa.String(length=20),
                server_default="none",
                nullable=False,
            ),
        )
    if "ocr_confidence" not in page_columns:
        op.add_column("pages", sa.Column("ocr_confidence", sa.Numeric(5, 1), nullable=True))
    if "quality_signals" not in page_columns:
        op.add_column(
            "pages",
            sa.Column(
                "quality_signals",
                postgresql.JSONB(astext_type=sa.Text()),
                server_default=sa.text("'{}'::jsonb"),
                nullable=False,
            ),
        )
    if "ocr_artifact_path" not in page_columns:
        op.add_column("pages", sa.Column("ocr_artifact_path", sa.Text(), nullable=True))
    if "updated_at" not in page_columns:
        op.add_column(
            "pages",
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.execute("UPDATE pages SET updated_at = created_at WHERE updated_at IS NULL")
        op.alter_column("pages", "updated_at", nullable=False)

    op.execute(
        "UPDATE pages SET "
        "native_text = text, search_text_source = 'native', quality_status = 'native_searchable' "
        "WHERE btrim(text) <> ''"
    )
    op.execute(
        "UPDATE pages SET "
        "native_text = '', search_text_source = 'none', quality_status = 'unclassified' "
        "WHERE btrim(text) = ''"
    )
    if "ck_pages_quality_status" not in _check_names(bind, "pages"):
        op.create_check_constraint(
            "ck_pages_quality_status",
            "pages",
            PAGE_QUALITY_CHECK,
        )

    run_columns = _column_names(bind, "processing_runs")
    if "page_id" not in run_columns:
        op.add_column(
            "processing_runs",
            sa.Column("page_id", sa.String(length=64), nullable=True),
        )
    if "metrics" not in run_columns:
        op.add_column(
            "processing_runs",
            sa.Column(
                "metrics",
                postgresql.JSONB(astext_type=sa.Text()),
                server_default=sa.text("'{}'::jsonb"),
                nullable=False,
            ),
        )
    if "artifacts" not in run_columns:
        op.add_column(
            "processing_runs",
            sa.Column(
                "artifacts",
                postgresql.JSONB(astext_type=sa.Text()),
                server_default=sa.text("'{}'::jsonb"),
                nullable=False,
            ),
        )
    if not _page_foreign_key_names(bind):
        op.create_foreign_key(
            "fk_processing_runs_page_id_pages",
            "processing_runs",
            "pages",
            ["page_id"],
            ["id"],
            ondelete="CASCADE",
        )
    if "ix_processing_runs_page_id" not in _index_names(bind, "processing_runs"):
        op.create_index("ix_processing_runs_page_id", "processing_runs", ["page_id"])

    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_passages_text_trgm "
        "ON passages USING gin (text gin_trgm_ops)"
    )


def downgrade() -> None:
    bind = op.get_bind()
    op.execute("DROP INDEX IF EXISTS ix_passages_text_trgm")

    run_indexes = _index_names(bind, "processing_runs")
    if "ix_processing_runs_page_id" in run_indexes:
        op.drop_index("ix_processing_runs_page_id", table_name="processing_runs")
    for constraint_name in _page_foreign_key_names(bind):
        op.drop_constraint(
            constraint_name,
            "processing_runs",
            type_="foreignkey",
        )
    run_columns = _column_names(bind, "processing_runs")
    for column_name in ("artifacts", "metrics", "page_id"):
        if column_name in run_columns:
            op.drop_column("processing_runs", column_name)

    if "ck_pages_quality_status" in _check_names(bind, "pages"):
        op.drop_constraint("ck_pages_quality_status", "pages", type_="check")
    page_columns = _column_names(bind, "pages")
    if "quality_status" in page_columns:
        op.execute(
            "UPDATE pages SET quality_status = CASE "
            "WHEN quality_status IN ('native_searchable', 'ocr_searchable') THEN 'searchable' "
            "ELSE 'empty_needs_ocr' END"
        )
    for column_name in (
        "updated_at",
        "ocr_artifact_path",
        "quality_signals",
        "ocr_confidence",
        "search_text_source",
        "ocr_text",
        "native_text",
    ):
        if column_name in page_columns:
            op.drop_column("pages", column_name)
    if "quality_status" in page_columns and "extraction_status" not in page_columns:
        op.alter_column(
            "pages",
            "quality_status",
            new_column_name="extraction_status",
            existing_type=sa.String(length=40),
            existing_nullable=False,
        )
