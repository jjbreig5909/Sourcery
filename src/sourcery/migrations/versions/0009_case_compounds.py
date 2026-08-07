"""Add M3 Case-compound and Finding recheck ledgers."""

import sqlalchemy as sa
from alembic import op


revision = "0009_case_compounds"
down_revision = "0008_thread_watch"
branch_labels = None
depends_on = None


# This is the current M3 compound-schema snapshot, intentionally independent
# of sourcery.models so future model changes cannot alter this historical step.
metadata = sa.MetaData()
sa.Table("entities", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("documents", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("findings", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("pages", metadata, sa.Column("id", sa.String(64), primary_key=True))

entity_concepts = sa.Table(
    "entity_concepts", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("name", sa.String(300), nullable=False),
    sa.Column("normalized_name", sa.String(300), nullable=False),
    sa.Column("entity_type", sa.String(80), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("normalized_name", "entity_type"),
)
entity_aliases = sa.Table(
    "entity_aliases", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("concept_id", sa.String(64), sa.ForeignKey("entity_concepts.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("alias", sa.String(300), nullable=False),
    sa.Column("normalized_alias", sa.String(300), nullable=False),
    sa.Column("entity_type", sa.String(80), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("normalized_alias", "entity_type"),
)
entity_concept_members = sa.Table(
    "entity_concept_members", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("concept_id", sa.String(64), sa.ForeignKey("entity_concepts.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("entity_id", sa.String(64), sa.ForeignKey("entities.id", ondelete="CASCADE"), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("entity_id"),
)
document_relationships = sa.Table(
    "document_relationships", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("parent_document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
    sa.Column("child_document_id", sa.String(64), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("relationship_type", sa.String(40), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("established_by", sa.String(200), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("parent_document_id", "child_document_id", "relationship_type"),
    sa.CheckConstraint("parent_document_id <> child_document_id", name="ck_document_relationships_distinct"),
    sa.CheckConstraint(
        "relationship_type IN ('revision', 'redaction_release', 'supersedes', 'duplicate_expression')",
        name="ck_document_relationships_type",
    ),
)
finding_recheck_proposals = sa.Table(
    "finding_recheck_proposals", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("finding_id", sa.String(64), sa.ForeignKey("findings.id", ondelete="CASCADE"), nullable=False, index=True),
    sa.Column("base_content_sha256", sa.String(64), nullable=False),
    sa.Column("base_updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("proposed_status", sa.String(40), nullable=False),
    sa.Column("proposed_assessment", sa.Text(), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("authoring_agent", sa.String(200), nullable=False),
    sa.Column("authoring_model", sa.String(200)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)
finding_recheck_evidence_refs = sa.Table(
    "finding_recheck_evidence_refs", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("proposal_id", sa.String(64), sa.ForeignKey("finding_recheck_proposals.id", ondelete="CASCADE"), nullable=False),
    sa.Column("page_id", sa.String(64), sa.ForeignKey("pages.id"), nullable=False, index=True),
    sa.Column("role", sa.String(40), nullable=False),
    sa.Column("excerpt", sa.Text(), nullable=False),
    sa.Column("note", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("proposal_id", "page_id", "role", "excerpt"),
    sa.CheckConstraint("role IN ('supporting', 'contradicting', 'limiting')", name="ck_finding_recheck_evidence_role"),
)
finding_recheck_decisions = sa.Table(
    "finding_recheck_decisions", metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("proposal_id", sa.String(64), sa.ForeignKey("finding_recheck_proposals.id", ondelete="CASCADE"), nullable=False),
    sa.Column("outcome", sa.String(40), nullable=False),
    sa.Column("reviewer", sa.String(200), nullable=False),
    sa.Column("decision_note", sa.Text(), nullable=False),
    sa.Column("applied_content_sha256", sa.String(64)),
    sa.Column("applied_updated_at", sa.DateTime(timezone=True)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("proposal_id"),
    sa.CheckConstraint("outcome IN ('accepted', 'rejected')", name="ck_finding_recheck_decisions_outcome"),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (
        entity_concepts,
        entity_aliases,
        entity_concept_members,
        document_relationships,
        finding_recheck_proposals,
        finding_recheck_evidence_refs,
        finding_recheck_decisions,
    ):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (
        finding_recheck_decisions,
        finding_recheck_evidence_refs,
        finding_recheck_proposals,
        document_relationships,
        entity_concept_members,
        entity_aliases,
        entity_concepts,
    ):
        table.drop(bind=bind, checkfirst=True)
