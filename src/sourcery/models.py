from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text as sql_text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    research_questions: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    source_policy: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str] = mapped_column(String(300), nullable=False)
    source_type: Mapped[str] = mapped_column(String(80), default="official_repository")
    source_page_url: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Capture(Base):
    __tablename__ = "captures"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    url: Mapped[str] = mapped_column(Text, nullable=False)
    referrer: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    http_status: Mapped[int | None] = mapped_column(Integer)
    response_metadata: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    collector: Mapped[str] = mapped_column(String(120), nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), default="started", nullable=False)
    error: Mapped[str | None] = mapped_column(Text)


class Asset(Base):
    __tablename__ = "assets"

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    media_type: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    capture_id: Mapped[str] = mapped_column(ForeignKey("captures.id"), unique=True)
    asset_sha256: Mapped[str] = mapped_column(ForeignKey("assets.sha256"), index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(40), default="acquired", nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Page(Base):
    __tablename__ = "pages"
    __table_args__ = (
        UniqueConstraint("document_id", "page_number"),
        CheckConstraint(
            "quality_status IN ("
            "'unclassified', 'native_searchable', 'blank', 'ocr_pending', "
            "'ocr_searchable', 'ocr_quarantined', 'ocr_failed'"
            ")",
            name="ck_pages_quality_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_label: Mapped[str] = mapped_column(String(80), nullable=False)
    text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    native_text: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    search_text_source: Mapped[str] = mapped_column(
        String(20), default="none", server_default="none", nullable=False
    )
    quality_status: Mapped[str] = mapped_column(String(40), nullable=False)
    ocr_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    quality_signals: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=sql_text("'{}'::jsonb"),
        nullable=False,
    )
    ocr_artifact_path: Mapped[str | None] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Passage(Base):
    __tablename__ = "passages"
    __table_args__ = (
        UniqueConstraint("page_id", "ordinal"),
        Index("ix_passages_search_vector", "search_vector", postgresql_using="gin"),
        Index(
            "ix_passages_text_trgm",
            "text",
            postgresql_using="gin",
            postgresql_ops={"text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    search_vector: Mapped[object] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', coalesce(text, ''))", persisted=True),
    )


class ProcessingRun(Base):
    __tablename__ = "processing_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    page_id: Mapped[str | None] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), index=True)
    tool: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    configuration: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    metrics: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=sql_text("'{}'::jsonb"),
        nullable=False,
    )
    artifacts: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=sql_text("'{}'::jsonb"),
        nullable=False,
    )
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    warnings: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (Index("ix_findings_search_vector", "search_vector", postgresql_using="gin"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    current_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    path: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    citations: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    counterevidence: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    coverage_limitations: Mapped[str] = mapped_column(Text, nullable=False)
    authoring_agent: Mapped[str] = mapped_column(String(120), nullable=False)
    authoring_model: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    search_vector: Mapped[object] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(question, '') || ' ' || coalesce(content, ''))",
            persisted=True,
        ),
    )


class CaseSection(Base):
    __tablename__ = "case_sections"
    __table_args__ = (
        UniqueConstraint("case_id", "id", name="uq_case_sections_case_id_id"),
        CheckConstraint("btrim(title) <> ''", name="ck_case_sections_title_nonblank"),
        CheckConstraint("display_order >= 0", name="ck_case_sections_display_order"),
        Index("ix_case_sections_case_order", "case_id", "display_order", "created_at", "id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Thread(Base):
    __tablename__ = "threads"
    __table_args__ = (
        UniqueConstraint("case_id", "id", name="uq_threads_case_id_id"),
        ForeignKeyConstraint(
            ["case_id", "section_id"],
            ["case_sections.case_id", "case_sections.id"],
            name="fk_threads_case_section",
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["case_id", "parent_thread_id"],
            ["threads.case_id", "threads.id"],
            name="fk_threads_case_parent",
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("parent_thread_id IS NULL OR parent_thread_id <> id", name="ck_threads_not_self_parent"),
        CheckConstraint("btrim(inquiry) <> ''", name="ck_threads_inquiry_nonblank"),
        CheckConstraint("title IS NULL OR btrim(title) <> ''", name="ck_threads_title_nonblank"),
        CheckConstraint("state IN ('active', 'waiting', 'resolved', 'dead')", name="ck_threads_state"),
        CheckConstraint("display_order >= 0", name="ck_threads_display_order"),
        Index("ix_threads_case_state_updated", "case_id", "state", sql_text("updated_at DESC"), "id"),
        Index("ix_threads_case_section_order", "case_id", "section_id", "display_order", "id"),
        Index("ix_threads_case_parent_order", "case_id", "parent_thread_id", "display_order", "id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    section_id: Mapped[str | None] = mapped_column(String(64))
    parent_thread_id: Mapped[str | None] = mapped_column(String(64))
    inquiry: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(String(300))
    state: Mapped[str] = mapped_column(String(40), default="active", nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ThreadRelation(Base):
    __tablename__ = "thread_relations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["case_id", "source_thread_id"],
            ["threads.case_id", "threads.id"],
            name="fk_thread_relations_case_source",
        ),
        ForeignKeyConstraint(
            ["case_id", "target_thread_id"],
            ["threads.case_id", "threads.id"],
            name="fk_thread_relations_case_target",
        ),
        CheckConstraint("source_thread_id <> target_thread_id", name="ck_thread_relations_distinct"),
        CheckConstraint(
            "relation_type IN ('depends_on', 'contradicts', 'shares_evidence', 'continuation_of', 'contributes_to')",
            name="ck_thread_relations_type",
        ),
        CheckConstraint("btrim(rationale) <> ''", name="ck_thread_relations_rationale_nonblank"),
        CheckConstraint("btrim(created_by) <> ''", name="ck_thread_relations_created_by_nonblank"),
        CheckConstraint(
            "(retired_at IS NULL AND retired_by IS NULL AND retirement_reason IS NULL) OR "
            "(retired_at IS NOT NULL AND retired_by IS NOT NULL AND btrim(retired_by) <> '' "
            "AND retirement_reason IS NOT NULL AND btrim(retirement_reason) <> '')",
            name="ck_thread_relations_retirement_fields",
        ),
        Index("ix_thread_relations_source_thread_id", "source_thread_id"),
        Index("ix_thread_relations_target_thread_id", "target_thread_id"),
        Index(
            "uq_thread_relations_active_identity",
            "source_thread_id",
            "target_thread_id",
            "relation_type",
            unique=True,
            postgresql_where=sql_text("retired_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)
    source_thread_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_thread_id: Mapped[str] = mapped_column(String(64), nullable=False)
    relation_type: Mapped[str] = mapped_column(String(40), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retired_by: Mapped[str | None] = mapped_column(String(200))
    retirement_reason: Mapped[str | None] = mapped_column(Text)


class ThreadCurrentRead(Base):
    __tablename__ = "thread_current_reads"
    __table_args__ = (
        UniqueConstraint("thread_id", "id", name="uq_thread_current_reads_thread_id_id"),
        UniqueConstraint("thread_id", "revision_number", name="uq_thread_current_reads_revision"),
        CheckConstraint("revision_number >= 1", name="ck_thread_current_reads_revision_number"),
        CheckConstraint("btrim(assessment) <> ''", name="ck_thread_current_reads_assessment_nonblank"),
        CheckConstraint("btrim(change_reason) <> ''", name="ck_thread_current_reads_change_reason_nonblank"),
        CheckConstraint("btrim(authoring_actor) <> ''", name="ck_thread_current_reads_actor_nonblank"),
        Index("ix_thread_current_reads_thread_revision", "thread_id", sql_text("revision_number DESC")),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    assessment: Mapped[str] = mapped_column(Text, nullable=False)
    uncertainty_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    next_move: Mapped[str] = mapped_column(Text, default="", nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    authoring_actor: Mapped[str] = mapped_column(String(200), nullable=False)
    authoring_model: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ThreadCurrentReadRef(Base):
    __tablename__ = "thread_current_read_refs"
    __table_args__ = (
        CheckConstraint(
            "(page_id IS NOT NULL AND finding_id IS NULL AND finding_content_sha256 IS NULL "
            "AND finding_updated_at IS NULL) OR "
            "(page_id IS NULL AND finding_id IS NOT NULL AND finding_content_sha256 IS NOT NULL "
            "AND char_length(finding_content_sha256) = 64 AND finding_updated_at IS NOT NULL)",
            name="ck_thread_current_read_refs_exactly_one_target",
        ),
        CheckConstraint("btrim(note) <> ''", name="ck_thread_current_read_refs_note_nonblank"),
        CheckConstraint("display_order >= 0", name="ck_thread_current_read_refs_display_order"),
        Index(
            "uq_thread_current_read_refs_page",
            "current_read_id",
            "page_id",
            unique=True,
            postgresql_where=sql_text("page_id IS NOT NULL"),
        ),
        Index(
            "uq_thread_current_read_refs_finding",
            "current_read_id",
            "finding_id",
            unique=True,
            postgresql_where=sql_text("finding_id IS NOT NULL"),
        ),
        Index("ix_thread_current_read_refs_order", "current_read_id", "display_order", "id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    current_read_id: Mapped[str] = mapped_column(ForeignKey("thread_current_reads.id", ondelete="CASCADE"), nullable=False)
    page_id: Mapped[str | None] = mapped_column(ForeignKey("pages.id"))
    finding_id: Mapped[str | None] = mapped_column(ForeignKey("findings.id"))
    finding_content_sha256: Mapped[str | None] = mapped_column(String(64))
    finding_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Resolution(Base):
    __tablename__ = "resolutions"
    __table_args__ = (
        UniqueConstraint("thread_id", "id", name="uq_resolutions_thread_id_id"),
        UniqueConstraint("thread_id", "revision_number", name="uq_resolutions_revision"),
        ForeignKeyConstraint(
            ["thread_id", "basis_current_read_id"],
            ["thread_current_reads.thread_id", "thread_current_reads.id"],
            name="fk_resolutions_thread_basis_read",
        ),
        ForeignKeyConstraint(
            ["thread_id", "supersedes_resolution_id"],
            ["resolutions.thread_id", "resolutions.id"],
            name="fk_resolutions_thread_supersedes",
        ),
        CheckConstraint("revision_number >= 1", name="ck_resolutions_revision_number"),
        CheckConstraint(
            "(revision_number = 1 AND supersedes_resolution_id IS NULL AND supersession_reason IS NULL) OR "
            "(revision_number > 1 AND supersedes_resolution_id IS NOT NULL AND supersession_reason IS NOT NULL "
            "AND btrim(supersession_reason) <> '')",
            name="ck_resolutions_supersession_fields",
        ),
        CheckConstraint("btrim(statement) <> ''", name="ck_resolutions_statement_nonblank"),
        CheckConstraint("btrim(stop_reason) <> ''", name="ck_resolutions_stop_reason_nonblank"),
        CheckConstraint("btrim(accepted_by) <> ''", name="ck_resolutions_accepted_by_nonblank"),
        Index("ix_resolutions_thread_revision", "thread_id", sql_text("revision_number DESC")),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    basis_current_read_id: Mapped[str] = mapped_column(String(64), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    remaining_uncertainty: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stop_reason: Mapped[str] = mapped_column(Text, nullable=False)
    supersedes_resolution_id: Mapped[str | None] = mapped_column(String(64))
    supersession_reason: Mapped[str | None] = mapped_column(Text)
    accepted_by: Mapped[str] = mapped_column(String(200), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ThreadStateChange(Base):
    __tablename__ = "thread_state_changes"
    __table_args__ = (
        UniqueConstraint("thread_id", "change_number", name="uq_thread_state_changes_number"),
        ForeignKeyConstraint(
            ["thread_id", "resolution_id"],
            ["resolutions.thread_id", "resolutions.id"],
            name="fk_thread_state_changes_thread_resolution",
        ),
        CheckConstraint("change_number >= 1", name="ck_thread_state_changes_number"),
        CheckConstraint(
            "prior_state IS NULL OR prior_state IN ('active', 'waiting', 'resolved', 'dead')",
            name="ck_thread_state_changes_prior_state",
        ),
        CheckConstraint(
            "new_state IN ('active', 'waiting', 'resolved', 'dead')",
            name="ck_thread_state_changes_new_state",
        ),
        CheckConstraint("prior_state IS NULL OR prior_state <> new_state", name="ck_thread_state_changes_not_same"),
        CheckConstraint(
            "(change_number = 1 AND prior_state IS NULL AND new_state = 'active') OR "
            "(change_number > 1 AND prior_state IS NOT NULL)",
            name="ck_thread_state_changes_initial",
        ),
        CheckConstraint(
            "(new_state = 'waiting' AND requested_input IS NOT NULL AND btrim(requested_input) <> '' "
            "AND decline_consequence IS NOT NULL AND btrim(decline_consequence) <> '') OR "
            "(new_state <> 'waiting' AND requested_input IS NULL AND decline_consequence IS NULL "
            "AND recommendation IS NULL)",
            name="ck_thread_state_changes_waiting_fields",
        ),
        CheckConstraint(
            "(new_state = 'resolved' AND resolution_id IS NOT NULL) OR "
            "(new_state <> 'resolved' AND resolution_id IS NULL)",
            name="ck_thread_state_changes_resolution",
        ),
        CheckConstraint("btrim(reason) <> ''", name="ck_thread_state_changes_reason_nonblank"),
        CheckConstraint("btrim(actor) <> ''", name="ck_thread_state_changes_actor_nonblank"),
        Index("ix_thread_state_changes_thread_number", "thread_id", sql_text("change_number DESC")),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    change_number: Mapped[int] = mapped_column(Integer, nullable=False)
    prior_state: Mapped[str | None] = mapped_column(String(40))
    new_state: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(200), nullable=False)
    requested_input: Mapped[str | None] = mapped_column(Text)
    decline_consequence: Mapped[str | None] = mapped_column(Text)
    recommendation: Mapped[str | None] = mapped_column(Text)
    resolution_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FindingContribution(Base):
    __tablename__ = "finding_contributions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["thread_id", "resolution_id"],
            ["resolutions.thread_id", "resolutions.id"],
            name="fk_finding_contributions_thread_resolution",
        ),
        CheckConstraint("display_order >= 0", name="ck_finding_contributions_display_order"),
        CheckConstraint("btrim(contribution_note) <> ''", name="ck_finding_contributions_note_nonblank"),
        CheckConstraint("btrim(created_by) <> ''", name="ck_finding_contributions_created_by_nonblank"),
        CheckConstraint(
            "(withdrawn_at IS NULL AND withdrawn_by IS NULL AND withdrawal_reason IS NULL) OR "
            "(withdrawn_at IS NOT NULL AND withdrawn_by IS NOT NULL AND btrim(withdrawn_by) <> '' "
            "AND withdrawal_reason IS NOT NULL AND btrim(withdrawal_reason) <> '')",
            name="ck_finding_contributions_withdrawal_fields",
        ),
        Index(
            "uq_finding_contributions_active_thread",
            "finding_id",
            "thread_id",
            unique=True,
            postgresql_where=sql_text("resolution_id IS NULL AND withdrawn_at IS NULL"),
        ),
        Index(
            "uq_finding_contributions_active_resolution",
            "finding_id",
            "thread_id",
            "resolution_id",
            unique=True,
            postgresql_where=sql_text("resolution_id IS NOT NULL AND withdrawn_at IS NULL"),
        ),
        Index("ix_finding_contributions_finding_order", "finding_id", "display_order", "created_at", "id"),
        Index("ix_finding_contributions_thread_id", "thread_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id", ondelete="CASCADE"), nullable=False)
    thread_id: Mapped[str] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    resolution_id: Mapped[str | None] = mapped_column(String(64))
    contribution_note: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_by: Mapped[str | None] = mapped_column(String(200))
    withdrawal_reason: Mapped[str | None] = mapped_column(Text)


class Entity(Base):
    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("case_id", "normalized_name", "entity_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(300), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EntityConcept(Base):
    __tablename__ = "entity_concepts"
    __table_args__ = (UniqueConstraint("normalized_name", "entity_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(300), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EntityAlias(Base):
    __tablename__ = "entity_aliases"
    __table_args__ = (UniqueConstraint("normalized_alias", "entity_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("entity_concepts.id", ondelete="CASCADE"), index=True)
    alias: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_alias: Mapped[str] = mapped_column(String(300), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EntityConceptMember(Base):
    __tablename__ = "entity_concept_members"
    __table_args__ = (UniqueConstraint("entity_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("entity_concepts.id", ondelete="CASCADE"), index=True)
    entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DocumentRelationship(Base):
    __tablename__ = "document_relationships"
    __table_args__ = (
        UniqueConstraint("parent_document_id", "child_document_id", "relationship_type"),
        CheckConstraint("parent_document_id <> child_document_id", name="ck_document_relationships_distinct"),
        CheckConstraint(
            "relationship_type IN ('revision', 'redaction_release', 'supersedes', 'duplicate_expression')",
            name="ck_document_relationships_type",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    parent_document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    child_document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    relationship_type: Mapped[str] = mapped_column(String(40), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    established_by: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FindingRecheckProposal(Base):
    __tablename__ = "finding_recheck_proposals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id", ondelete="CASCADE"), index=True)
    base_content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    base_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    proposed_status: Mapped[str] = mapped_column(String(40), nullable=False)
    proposed_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    authoring_agent: Mapped[str] = mapped_column(String(200), nullable=False)
    authoring_model: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FindingRecheckEvidenceRef(Base):
    __tablename__ = "finding_recheck_evidence_refs"
    __table_args__ = (
        UniqueConstraint("proposal_id", "page_id", "role", "excerpt"),
        CheckConstraint("role IN ('supporting', 'contradicting', 'limiting')", name="ck_finding_recheck_evidence_role"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("finding_recheck_proposals.id", ondelete="CASCADE"))
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id"), index=True)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FindingRecheckDecision(Base):
    __tablename__ = "finding_recheck_decisions"
    __table_args__ = (CheckConstraint("outcome IN ('accepted', 'rejected')", name="ck_finding_recheck_decisions_outcome"), UniqueConstraint("proposal_id"))

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("finding_recheck_proposals.id", ondelete="CASCADE"))
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(200), nullable=False)
    decision_note: Mapped[str] = mapped_column(Text, nullable=False)
    applied_content_sha256: Mapped[str | None] = mapped_column(String(64))
    applied_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Corkboard(Base):
    __tablename__ = "corkboards"
    __table_args__ = (UniqueConstraint("case_id", "name"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CorkboardCard(Base):
    __tablename__ = "corkboard_cards"
    __table_args__ = (
        CheckConstraint(
            "(page_id IS NOT NULL AND entity_id IS NULL) OR (page_id IS NULL AND entity_id IS NOT NULL)",
            name="ck_corkboard_cards_exactly_one_target",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    corkboard_id: Mapped[str] = mapped_column(ForeignKey("corkboards.id", ondelete="CASCADE"), index=True)
    card_type: Mapped[str] = mapped_column(String(40), nullable=False)
    page_id: Mapped[str | None] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"), index=True)
    entity_id: Mapped[str | None] = mapped_column(ForeignKey("entities.id", ondelete="CASCADE"), index=True)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    x: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    y: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


Index(
    "uq_corkboard_cards_board_page",
    CorkboardCard.corkboard_id,
    CorkboardCard.page_id,
    unique=True,
    postgresql_where=CorkboardCard.page_id.is_not(None),
)
Index(
    "uq_corkboard_cards_board_entity",
    CorkboardCard.corkboard_id,
    CorkboardCard.entity_id,
    unique=True,
    postgresql_where=CorkboardCard.entity_id.is_not(None),
)


class CorkboardEdge(Base):
    __tablename__ = "corkboard_edges"
    __table_args__ = (
        CheckConstraint(
            "(status = 'hypothesis' AND style = 'red_string') OR "
            "(status = 'inferred' AND style = 'dashed') OR "
            "(status = 'evidenced' AND style = 'solid') OR "
            "(status = 'snipped' AND style = 'snipped')",
            name="ck_corkboard_edges_state_style",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    corkboard_id: Mapped[str] = mapped_column(ForeignKey("corkboards.id", ondelete="CASCADE"), index=True)
    source_card_id: Mapped[str] = mapped_column(ForeignKey("corkboard_cards.id", ondelete="CASCADE"))
    target_card_id: Mapped[str] = mapped_column(ForeignKey("corkboard_cards.id", ondelete="CASCADE"))
    relationship: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="hypothesis", nullable=False)
    style: Mapped[str] = mapped_column(String(40), default="red_string", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EdgeRevisionProposal(Base):
    __tablename__ = "edge_revision_proposals"
    __table_args__ = (
        CheckConstraint(
            "(proposed_status = 'hypothesis' AND proposed_style = 'red_string') OR "
            "(proposed_status = 'inferred' AND proposed_style = 'dashed') OR "
            "(proposed_status = 'evidenced' AND proposed_style = 'solid') OR "
            "(proposed_status = 'snipped' AND proposed_style = 'snipped')",
            name="ck_edge_revision_proposals_state_style",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    edge_id: Mapped[str] = mapped_column(ForeignKey("corkboard_edges.id"), index=True)
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    base_relationship: Mapped[str] = mapped_column(Text, nullable=False)
    base_status: Mapped[str] = mapped_column(String(40), nullable=False)
    base_style: Mapped[str] = mapped_column(String(40), nullable=False)
    proposed_relationship: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_status: Mapped[str] = mapped_column(String(40), nullable=False)
    proposed_style: Mapped[str] = mapped_column(String(40), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    inference: Mapped[str] = mapped_column(Text, default="", nullable=False)
    authoring_agent: Mapped[str] = mapped_column(String(200), nullable=False)
    authoring_model: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EdgeEvidenceRef(Base):
    __tablename__ = "edge_evidence_refs"
    __table_args__ = (
        UniqueConstraint("proposal_id", "page_id", "role", "excerpt"),
        CheckConstraint(
            "role IN ('supporting', 'contradicting', 'limiting')",
            name="ck_edge_evidence_refs_role",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("edge_revision_proposals.id"), index=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id"), index=True)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EdgeRevisionDecision(Base):
    __tablename__ = "edge_revision_decisions"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('accepted', 'rejected')",
            name="ck_edge_revision_decisions_outcome",
        ),
        CheckConstraint(
            "(outcome = 'accepted' "
            "AND applied_relationship IS NOT NULL "
            "AND applied_status IS NOT NULL "
            "AND applied_style IS NOT NULL "
            "AND applied_rationale IS NOT NULL "
            "AND applied_inference IS NOT NULL "
            "AND applied_version IS NOT NULL) OR "
            "(outcome = 'rejected' "
            "AND applied_relationship IS NULL "
            "AND applied_status IS NULL "
            "AND applied_style IS NULL "
            "AND applied_rationale IS NULL "
            "AND applied_inference IS NULL "
            "AND applied_version IS NULL)",
            name="ck_edge_revision_decisions_application",
        ),
        UniqueConstraint("proposal_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("edge_revision_proposals.id"), index=True)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(200), nullable=False)
    decision_note: Mapped[str] = mapped_column(Text, nullable=False)
    observed_version: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_relationship: Mapped[str] = mapped_column(Text, nullable=False)
    observed_status: Mapped[str] = mapped_column(String(40), nullable=False)
    observed_style: Mapped[str] = mapped_column(String(40), nullable=False)
    applied_relationship: Mapped[str | None] = mapped_column(Text)
    applied_status: Mapped[str | None] = mapped_column(String(40))
    applied_style: Mapped[str | None] = mapped_column(String(40))
    applied_rationale: Mapped[str | None] = mapped_column(Text)
    applied_inference: Mapped[str | None] = mapped_column(Text)
    applied_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ThreadPull(Base):
    __tablename__ = "thread_pulls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    corkboard_id: Mapped[str] = mapped_column(ForeignKey("corkboards.id", ondelete="CASCADE"), index=True)
    edge_id: Mapped[str] = mapped_column(ForeignKey("corkboard_edges.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    queries: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    result_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    results: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    result_page_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ThreadWatch(Base):
    __tablename__ = "thread_watches"
    __table_args__ = (
        UniqueConstraint("edge_id"),
        CheckConstraint("result_limit BETWEEN 1 AND 20", name="ck_thread_watches_result_limit"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    edge_id: Mapped[str] = mapped_column(ForeignKey("corkboard_edges.id", ondelete="CASCADE"))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    queries: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    result_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ThreadWatchRun(Base):
    __tablename__ = "thread_watch_runs"
    __table_args__ = (
        UniqueConstraint("watch_id", "document_id", name="uq_thread_watch_runs_watch_document"),
        CheckConstraint(
            "outcome IN ('no_new_evidence', 'candidate_evidence', 'failed')",
            name="ck_thread_watch_runs_outcome",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    watch_id: Mapped[str] = mapped_column(ForeignKey("thread_watches.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    results: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    result_page_ids: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    failure: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceFeed(Base):
    __tablename__ = "source_feeds"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), unique=True, index=True)
    connector: Mapped[str] = mapped_column(String(80), nullable=False)
    configuration: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    next_poll_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class SourceScoutWatch(Base):
    __tablename__ = "source_scout_watches"
    __table_args__ = (UniqueConstraint("fingerprint"), Index("ix_source_scout_watches_due", "enabled", "next_poll_at"))

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    connector: Mapped[str] = mapped_column(String(80), nullable=False)
    configuration: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    next_poll_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class CollectionProposal(Base):
    __tablename__ = "collection_proposals"
    __table_args__ = (
        UniqueConstraint("fingerprint"),
        UniqueConstraint("case_id"),
        CheckConstraint("state IN ('pending', 'accepted', 'rejected')", name="ck_collection_proposals_state"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    watch_id: Mapped[str | None] = mapped_column(ForeignKey("source_scout_watches.id", ondelete="SET NULL"), index=True)
    connector: Mapped[str] = mapped_column(String(80), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    case_spec: Mapped[dict] = mapped_column(JSONB, nullable=False)
    source_spec: Mapped[dict] = mapped_column(JSONB, nullable=False)
    feed_spec: Mapped[dict] = mapped_column(JSONB, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    discovery_receipt: Mapped[dict] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(String(40), default="pending", nullable=False, index=True)
    reviewer: Mapped[str | None] = mapped_column(String(200))
    decision_note: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    case_id: Mapped[str | None] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("state IN ('queued', 'leased', 'succeeded', 'failed')", name="ck_jobs_state"),
        CheckConstraint("attempts >= 0 AND max_attempts > 0", name="ck_jobs_attempts"),
        Index("ix_jobs_claim", "state", "available_at", "priority", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    state: Mapped[str] = mapped_column(String(40), default="queued", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    leased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    leased_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    lease_owner: Mapped[str | None] = mapped_column(String(200))
    last_error: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
