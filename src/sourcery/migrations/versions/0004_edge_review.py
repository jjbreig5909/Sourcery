"""Add evidence-rigorous Corkboard edge review."""

import sqlalchemy as sa
from alembic import op


revision = "0004_edge_review"
down_revision = "0003_interactive_corkboard"
branch_labels = None
depends_on = None


metadata = sa.MetaData()
# Parent-table stubs resolve foreign keys without importing mutable ORM metadata.
sa.Table("corkboard_edges", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("pages", metadata, sa.Column("id", sa.String(64), primary_key=True))
edge_revision_proposals = sa.Table(
    "edge_revision_proposals", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("edge_id", sa.String(64), sa.ForeignKey("corkboard_edges.id"), nullable=False, index=True),
    sa.Column("base_version", sa.Integer(), nullable=False),
    sa.Column("base_relationship", sa.Text(), nullable=False),
    sa.Column("base_status", sa.String(40), nullable=False),
    sa.Column("base_style", sa.String(40), nullable=False),
    sa.Column("proposed_relationship", sa.Text(), nullable=False),
    sa.Column("proposed_status", sa.String(40), nullable=False),
    sa.Column("proposed_style", sa.String(40), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("inference", sa.Text(), nullable=False),
    sa.Column("authoring_agent", sa.String(200), nullable=False),
    sa.Column("authoring_model", sa.String(200)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        "(proposed_status = 'hypothesis' AND proposed_style = 'red_string') OR "
        "(proposed_status = 'inferred' AND proposed_style = 'dashed') OR "
        "(proposed_status = 'evidenced' AND proposed_style = 'solid') OR "
        "(proposed_status = 'snipped' AND proposed_style = 'snipped')",
        name="ck_edge_revision_proposals_state_style",
    ),
)
edge_evidence_refs = sa.Table(
    "edge_evidence_refs", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("proposal_id", sa.String(64), sa.ForeignKey("edge_revision_proposals.id"), nullable=False, index=True),
    sa.Column("page_id", sa.String(64), sa.ForeignKey("pages.id"), nullable=False, index=True),
    sa.Column("role", sa.String(40), nullable=False),
    sa.Column("excerpt", sa.Text(), nullable=False),
    sa.Column("note", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("proposal_id", "page_id", "role", "excerpt"),
    sa.CheckConstraint("role IN ('supporting', 'contradicting', 'limiting')", name="ck_edge_evidence_refs_role"),
)
edge_revision_decisions = sa.Table(
    "edge_revision_decisions", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("proposal_id", sa.String(64), sa.ForeignKey("edge_revision_proposals.id"), nullable=False, index=True),
    sa.Column("outcome", sa.String(40), nullable=False),
    sa.Column("reviewer", sa.String(200), nullable=False),
    sa.Column("decision_note", sa.Text(), nullable=False),
    sa.Column("observed_version", sa.Integer(), nullable=False),
    sa.Column("observed_relationship", sa.Text(), nullable=False),
    sa.Column("observed_status", sa.String(40), nullable=False),
    sa.Column("observed_style", sa.String(40), nullable=False),
    sa.Column("applied_relationship", sa.Text()),
    sa.Column("applied_status", sa.String(40)),
    sa.Column("applied_style", sa.String(40)),
    sa.Column("applied_rationale", sa.Text()),
    sa.Column("applied_inference", sa.Text()),
    sa.Column("applied_version", sa.Integer()),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("proposal_id"),
    sa.CheckConstraint("outcome IN ('accepted', 'rejected')", name="ck_edge_revision_decisions_outcome"),
    sa.CheckConstraint(
        "(outcome = 'accepted' AND applied_relationship IS NOT NULL AND applied_status IS NOT NULL "
        "AND applied_style IS NOT NULL AND applied_rationale IS NOT NULL "
        "AND applied_inference IS NOT NULL AND applied_version IS NOT NULL) OR "
        "(outcome = 'rejected' AND applied_relationship IS NULL AND applied_status IS NULL "
        "AND applied_style IS NULL AND applied_rationale IS NULL "
        "AND applied_inference IS NULL AND applied_version IS NULL)",
        name="ck_edge_revision_decisions_application",
    ),
)


def _column_names(bind, table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns(table_name)}


def _check_names(bind, table_name: str) -> set[str]:
    return {constraint["name"] for constraint in sa.inspect(bind).get_check_constraints(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    edge_columns = _column_names(bind, "corkboard_edges")
    if "version" not in edge_columns:
        op.add_column("corkboard_edges", sa.Column("version", sa.Integer(), server_default="1", nullable=False))
    if "updated_at" not in edge_columns:
        op.add_column("corkboard_edges", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        op.execute("UPDATE corkboard_edges SET updated_at = created_at WHERE updated_at IS NULL")
        op.alter_column("corkboard_edges", "updated_at", nullable=False)
    if "ck_corkboard_edges_state_style" not in _check_names(bind, "corkboard_edges"):
        op.create_check_constraint(
            "ck_corkboard_edges_state_style", "corkboard_edges",
            "(status = 'hypothesis' AND style = 'red_string') OR "
            "(status = 'inferred' AND style = 'dashed') OR "
            "(status = 'evidenced' AND style = 'solid') OR "
            "(status = 'snipped' AND style = 'snipped')",
        )
    for table in (edge_revision_proposals, edge_evidence_refs, edge_revision_decisions):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (edge_revision_decisions, edge_evidence_refs, edge_revision_proposals):
        table.drop(bind=bind, checkfirst=True)
    if "ck_corkboard_edges_state_style" in _check_names(bind, "corkboard_edges"):
        op.drop_constraint("ck_corkboard_edges_state_style", "corkboard_edges", type_="check")
    edge_columns = _column_names(bind, "corkboard_edges")
    if "updated_at" in edge_columns:
        op.drop_column("corkboard_edges", "updated_at")
    if "version" in edge_columns:
        op.drop_column("corkboard_edges", "version")
