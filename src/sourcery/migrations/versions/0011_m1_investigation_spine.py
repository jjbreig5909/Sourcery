"""Add the M1 additive investigation spine."""

import sqlalchemy as sa
from alembic import op


revision = "0011_m1_investigation_spine"
down_revision = "0010_collection_scout"
branch_labels = None
depends_on = None


# This fixed M1 snapshot deliberately does not import sourcery.models. Future
# ORM changes must never alter the historical migration contract.
metadata = sa.MetaData()
sa.Table("cases", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("pages", metadata, sa.Column("id", sa.String(64), primary_key=True))
sa.Table("findings", metadata, sa.Column("id", sa.String(64), primary_key=True))

case_sections = sa.Table(
    "case_sections",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
    sa.Column("title", sa.String(300), nullable=False),
    sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("case_id", "id", name="uq_case_sections_case_id_id"),
    sa.CheckConstraint("btrim(title) <> ''", name="ck_case_sections_title_nonblank"),
    sa.CheckConstraint("display_order >= 0", name="ck_case_sections_display_order"),
    sa.Index("ix_case_sections_case_order", "case_id", "display_order", "created_at", "id"),
)

threads = sa.Table(
    "threads",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
    sa.Column("section_id", sa.String(64)),
    sa.Column("parent_thread_id", sa.String(64)),
    sa.Column("inquiry", sa.Text(), nullable=False),
    sa.Column("title", sa.String(300)),
    sa.Column("state", sa.String(40), nullable=False, server_default=sa.text("'active'")),
    sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("case_id", "id", name="uq_threads_case_id_id"),
    sa.ForeignKeyConstraint(
        ["case_id", "section_id"],
        ["case_sections.case_id", "case_sections.id"],
        name="fk_threads_case_section",
        deferrable=True,
        initially="DEFERRED",
    ),
    sa.ForeignKeyConstraint(
        ["case_id", "parent_thread_id"],
        ["threads.case_id", "threads.id"],
        name="fk_threads_case_parent",
        deferrable=True,
        initially="DEFERRED",
    ),
    sa.CheckConstraint("parent_thread_id IS NULL OR parent_thread_id <> id", name="ck_threads_not_self_parent"),
    sa.CheckConstraint("btrim(inquiry) <> ''", name="ck_threads_inquiry_nonblank"),
    sa.CheckConstraint("title IS NULL OR btrim(title) <> ''", name="ck_threads_title_nonblank"),
    sa.CheckConstraint("state IN ('active', 'waiting', 'resolved', 'dead')", name="ck_threads_state"),
    sa.CheckConstraint("display_order >= 0", name="ck_threads_display_order"),
    sa.Index("ix_threads_case_state_updated", "case_id", "state", sa.text("updated_at DESC"), "id"),
    sa.Index("ix_threads_case_section_order", "case_id", "section_id", "display_order", "id"),
    sa.Index("ix_threads_case_parent_order", "case_id", "parent_thread_id", "display_order", "id"),
)

thread_relations = sa.Table(
    "thread_relations",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("case_id", sa.String(64), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
    sa.Column("source_thread_id", sa.String(64), nullable=False),
    sa.Column("target_thread_id", sa.String(64), nullable=False),
    sa.Column("relation_type", sa.String(40), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("created_by", sa.String(200), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("retired_at", sa.DateTime(timezone=True)),
    sa.Column("retired_by", sa.String(200)),
    sa.Column("retirement_reason", sa.Text()),
    sa.ForeignKeyConstraint(
        ["case_id", "source_thread_id"],
        ["threads.case_id", "threads.id"],
        name="fk_thread_relations_case_source",
    ),
    sa.ForeignKeyConstraint(
        ["case_id", "target_thread_id"],
        ["threads.case_id", "threads.id"],
        name="fk_thread_relations_case_target",
    ),
    sa.CheckConstraint("source_thread_id <> target_thread_id", name="ck_thread_relations_distinct"),
    sa.CheckConstraint(
        "relation_type IN ('depends_on', 'contradicts', 'shares_evidence', 'continuation_of', 'contributes_to')",
        name="ck_thread_relations_type",
    ),
    sa.CheckConstraint("btrim(rationale) <> ''", name="ck_thread_relations_rationale_nonblank"),
    sa.CheckConstraint("btrim(created_by) <> ''", name="ck_thread_relations_created_by_nonblank"),
    sa.CheckConstraint(
        "(retired_at IS NULL AND retired_by IS NULL AND retirement_reason IS NULL) OR "
        "(retired_at IS NOT NULL AND retired_by IS NOT NULL AND btrim(retired_by) <> '' "
        "AND retirement_reason IS NOT NULL AND btrim(retirement_reason) <> '')",
        name="ck_thread_relations_retirement_fields",
    ),
    sa.Index("ix_thread_relations_source_thread_id", "source_thread_id"),
    sa.Index("ix_thread_relations_target_thread_id", "target_thread_id"),
    sa.Index(
        "uq_thread_relations_active_identity",
        "source_thread_id",
        "target_thread_id",
        "relation_type",
        unique=True,
        postgresql_where=sa.text("retired_at IS NULL"),
    ),
)

thread_current_reads = sa.Table(
    "thread_current_reads",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("thread_id", sa.String(64), sa.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False),
    sa.Column("revision_number", sa.Integer(), nullable=False),
    sa.Column("assessment", sa.Text(), nullable=False),
    sa.Column("uncertainty_summary", sa.Text(), nullable=False, server_default=sa.text("''")),
    sa.Column("next_move", sa.Text(), nullable=False, server_default=sa.text("''")),
    sa.Column("change_reason", sa.Text(), nullable=False),
    sa.Column("authoring_actor", sa.String(200), nullable=False),
    sa.Column("authoring_model", sa.String(200)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("thread_id", "id", name="uq_thread_current_reads_thread_id_id"),
    sa.UniqueConstraint("thread_id", "revision_number", name="uq_thread_current_reads_revision"),
    sa.CheckConstraint("revision_number >= 1", name="ck_thread_current_reads_revision_number"),
    sa.CheckConstraint("btrim(assessment) <> ''", name="ck_thread_current_reads_assessment_nonblank"),
    sa.CheckConstraint("btrim(change_reason) <> ''", name="ck_thread_current_reads_change_reason_nonblank"),
    sa.CheckConstraint("btrim(authoring_actor) <> ''", name="ck_thread_current_reads_actor_nonblank"),
    sa.Index("ix_thread_current_reads_thread_revision", "thread_id", sa.text("revision_number DESC")),
)

thread_current_read_refs = sa.Table(
    "thread_current_read_refs",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("current_read_id", sa.String(64), sa.ForeignKey("thread_current_reads.id", ondelete="CASCADE"), nullable=False),
    sa.Column("page_id", sa.String(64), sa.ForeignKey("pages.id")),
    sa.Column("finding_id", sa.String(64), sa.ForeignKey("findings.id")),
    sa.Column("finding_content_sha256", sa.String(64)),
    sa.Column("finding_updated_at", sa.DateTime(timezone=True)),
    sa.Column("note", sa.Text(), nullable=False),
    sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(
        "(page_id IS NOT NULL AND finding_id IS NULL AND finding_content_sha256 IS NULL "
        "AND finding_updated_at IS NULL) OR "
        "(page_id IS NULL AND finding_id IS NOT NULL AND finding_content_sha256 IS NOT NULL "
        "AND char_length(finding_content_sha256) = 64 AND finding_updated_at IS NOT NULL)",
        name="ck_thread_current_read_refs_exactly_one_target",
    ),
    sa.CheckConstraint("btrim(note) <> ''", name="ck_thread_current_read_refs_note_nonblank"),
    sa.CheckConstraint("display_order >= 0", name="ck_thread_current_read_refs_display_order"),
    sa.Index(
        "uq_thread_current_read_refs_page",
        "current_read_id",
        "page_id",
        unique=True,
        postgresql_where=sa.text("page_id IS NOT NULL"),
    ),
    sa.Index(
        "uq_thread_current_read_refs_finding",
        "current_read_id",
        "finding_id",
        unique=True,
        postgresql_where=sa.text("finding_id IS NOT NULL"),
    ),
    sa.Index("ix_thread_current_read_refs_order", "current_read_id", "display_order", "id"),
)

resolutions = sa.Table(
    "resolutions",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("thread_id", sa.String(64), sa.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False),
    sa.Column("revision_number", sa.Integer(), nullable=False),
    sa.Column("basis_current_read_id", sa.String(64), nullable=False),
    sa.Column("statement", sa.Text(), nullable=False),
    sa.Column("remaining_uncertainty", sa.Text(), nullable=False, server_default=sa.text("''")),
    sa.Column("stop_reason", sa.Text(), nullable=False),
    sa.Column("supersedes_resolution_id", sa.String(64)),
    sa.Column("supersession_reason", sa.Text()),
    sa.Column("accepted_by", sa.String(200), nullable=False),
    sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("thread_id", "id", name="uq_resolutions_thread_id_id"),
    sa.UniqueConstraint("thread_id", "revision_number", name="uq_resolutions_revision"),
    sa.ForeignKeyConstraint(
        ["thread_id", "basis_current_read_id"],
        ["thread_current_reads.thread_id", "thread_current_reads.id"],
        name="fk_resolutions_thread_basis_read",
    ),
    sa.ForeignKeyConstraint(
        ["thread_id", "supersedes_resolution_id"],
        ["resolutions.thread_id", "resolutions.id"],
        name="fk_resolutions_thread_supersedes",
    ),
    sa.CheckConstraint("revision_number >= 1", name="ck_resolutions_revision_number"),
    sa.CheckConstraint(
        "(revision_number = 1 AND supersedes_resolution_id IS NULL AND supersession_reason IS NULL) OR "
        "(revision_number > 1 AND supersedes_resolution_id IS NOT NULL AND supersession_reason IS NOT NULL "
        "AND btrim(supersession_reason) <> '')",
        name="ck_resolutions_supersession_fields",
    ),
    sa.CheckConstraint("btrim(statement) <> ''", name="ck_resolutions_statement_nonblank"),
    sa.CheckConstraint("btrim(stop_reason) <> ''", name="ck_resolutions_stop_reason_nonblank"),
    sa.CheckConstraint("btrim(accepted_by) <> ''", name="ck_resolutions_accepted_by_nonblank"),
    sa.Index("ix_resolutions_thread_revision", "thread_id", sa.text("revision_number DESC")),
)

thread_state_changes = sa.Table(
    "thread_state_changes",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("thread_id", sa.String(64), sa.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False),
    sa.Column("change_number", sa.Integer(), nullable=False),
    sa.Column("prior_state", sa.String(40)),
    sa.Column("new_state", sa.String(40), nullable=False),
    sa.Column("reason", sa.Text(), nullable=False),
    sa.Column("actor", sa.String(200), nullable=False),
    sa.Column("requested_input", sa.Text()),
    sa.Column("decline_consequence", sa.Text()),
    sa.Column("recommendation", sa.Text()),
    sa.Column("resolution_id", sa.String(64)),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.UniqueConstraint("thread_id", "change_number", name="uq_thread_state_changes_number"),
    sa.ForeignKeyConstraint(
        ["thread_id", "resolution_id"],
        ["resolutions.thread_id", "resolutions.id"],
        name="fk_thread_state_changes_thread_resolution",
    ),
    sa.CheckConstraint("change_number >= 1", name="ck_thread_state_changes_number"),
    sa.CheckConstraint(
        "prior_state IS NULL OR prior_state IN ('active', 'waiting', 'resolved', 'dead')",
        name="ck_thread_state_changes_prior_state",
    ),
    sa.CheckConstraint(
        "new_state IN ('active', 'waiting', 'resolved', 'dead')",
        name="ck_thread_state_changes_new_state",
    ),
    sa.CheckConstraint("prior_state IS NULL OR prior_state <> new_state", name="ck_thread_state_changes_not_same"),
    sa.CheckConstraint(
        "(change_number = 1 AND prior_state IS NULL AND new_state = 'active') OR "
        "(change_number > 1 AND prior_state IS NOT NULL)",
        name="ck_thread_state_changes_initial",
    ),
    sa.CheckConstraint(
        "(new_state = 'waiting' AND requested_input IS NOT NULL AND btrim(requested_input) <> '' "
        "AND decline_consequence IS NOT NULL AND btrim(decline_consequence) <> '') OR "
        "(new_state <> 'waiting' AND requested_input IS NULL AND decline_consequence IS NULL "
        "AND recommendation IS NULL)",
        name="ck_thread_state_changes_waiting_fields",
    ),
    sa.CheckConstraint(
        "(new_state = 'resolved' AND resolution_id IS NOT NULL) OR "
        "(new_state <> 'resolved' AND resolution_id IS NULL)",
        name="ck_thread_state_changes_resolution",
    ),
    sa.CheckConstraint("btrim(reason) <> ''", name="ck_thread_state_changes_reason_nonblank"),
    sa.CheckConstraint("btrim(actor) <> ''", name="ck_thread_state_changes_actor_nonblank"),
    sa.Index("ix_thread_state_changes_thread_number", "thread_id", sa.text("change_number DESC")),
)

finding_contributions = sa.Table(
    "finding_contributions",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("finding_id", sa.String(64), sa.ForeignKey("findings.id", ondelete="CASCADE"), nullable=False),
    sa.Column("thread_id", sa.String(64), sa.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False),
    sa.Column("resolution_id", sa.String(64)),
    sa.Column("contribution_note", sa.Text(), nullable=False),
    sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
    sa.Column("created_by", sa.String(200), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
    sa.Column("withdrawn_by", sa.String(200)),
    sa.Column("withdrawal_reason", sa.Text()),
    sa.ForeignKeyConstraint(
        ["thread_id", "resolution_id"],
        ["resolutions.thread_id", "resolutions.id"],
        name="fk_finding_contributions_thread_resolution",
    ),
    sa.CheckConstraint("display_order >= 0", name="ck_finding_contributions_display_order"),
    sa.CheckConstraint("btrim(contribution_note) <> ''", name="ck_finding_contributions_note_nonblank"),
    sa.CheckConstraint("btrim(created_by) <> ''", name="ck_finding_contributions_created_by_nonblank"),
    sa.CheckConstraint(
        "(withdrawn_at IS NULL AND withdrawn_by IS NULL AND withdrawal_reason IS NULL) OR "
        "(withdrawn_at IS NOT NULL AND withdrawn_by IS NOT NULL AND btrim(withdrawn_by) <> '' "
        "AND withdrawal_reason IS NOT NULL AND btrim(withdrawal_reason) <> '')",
        name="ck_finding_contributions_withdrawal_fields",
    ),
    sa.Index(
        "uq_finding_contributions_active_thread",
        "finding_id",
        "thread_id",
        unique=True,
        postgresql_where=sa.text("resolution_id IS NULL AND withdrawn_at IS NULL"),
    ),
    sa.Index(
        "uq_finding_contributions_active_resolution",
        "finding_id",
        "thread_id",
        "resolution_id",
        unique=True,
        postgresql_where=sa.text("resolution_id IS NOT NULL AND withdrawn_at IS NULL"),
    ),
    sa.Index("ix_finding_contributions_finding_order", "finding_id", "display_order", "created_at", "id"),
    sa.Index("ix_finding_contributions_thread_id", "thread_id"),
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in (
        case_sections,
        threads,
        thread_relations,
        thread_current_reads,
        thread_current_read_refs,
        resolutions,
        thread_state_changes,
        finding_contributions,
    ):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for table in (
        finding_contributions,
        thread_state_changes,
        resolutions,
        thread_current_read_refs,
        thread_current_reads,
        thread_relations,
        threads,
        case_sections,
    ):
        table.drop(bind=bind, checkfirst=True)
