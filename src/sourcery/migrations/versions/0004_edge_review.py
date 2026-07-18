"""Add evidence-rigorous Corkboard edge review."""

import sqlalchemy as sa
from alembic import op

from sourcery.models import Base


revision = "0004_edge_review"
down_revision = "0003_interactive_corkboard"
branch_labels = None
depends_on = None


def _column_names(bind, table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns(table_name)}


def _check_names(bind, table_name: str) -> set[str]:
    return {constraint["name"] for constraint in sa.inspect(bind).get_check_constraints(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    edge_columns = _column_names(bind, "corkboard_edges")
    if "version" not in edge_columns:
        op.add_column(
            "corkboard_edges",
            sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        )
    if "updated_at" not in edge_columns:
        op.add_column(
            "corkboard_edges",
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.execute("UPDATE corkboard_edges SET updated_at = created_at WHERE updated_at IS NULL")
        op.alter_column("corkboard_edges", "updated_at", nullable=False)

    if "ck_corkboard_edges_state_style" not in _check_names(bind, "corkboard_edges"):
        op.create_check_constraint(
            "ck_corkboard_edges_state_style",
            "corkboard_edges",
            "(status = 'hypothesis' AND style = 'red_string') OR "
            "(status = 'inferred' AND style = 'dashed') OR "
            "(status = 'evidenced' AND style = 'solid') OR "
            "(status = 'snipped' AND style = 'snipped')",
        )

    for table_name in (
        "edge_revision_proposals",
        "edge_evidence_refs",
        "edge_revision_decisions",
    ):
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table_name in (
        "edge_revision_decisions",
        "edge_evidence_refs",
        "edge_revision_proposals",
    ):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)

    if "ck_corkboard_edges_state_style" in _check_names(bind, "corkboard_edges"):
        op.drop_constraint(
            "ck_corkboard_edges_state_style",
            "corkboard_edges",
            type_="check",
        )
    edge_columns = _column_names(bind, "corkboard_edges")
    if "updated_at" in edge_columns:
        op.drop_column("corkboard_edges", "updated_at")
    if "version" in edge_columns:
        op.drop_column("corkboard_edges", "version")
