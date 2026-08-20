import os
from datetime import datetime, timezone
from hashlib import sha256

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from m1_fixture import (
    FDA_ASSET_SHA256,
    FDA_DOCUMENT_ID,
    FDA_PAGE_ID,
    FEDERAL_REGISTER_CASE_ID,
    FEDERAL_REGISTER_FINDING_ID,
    FEDERAL_REGISTER_LEGACY_RECEIPT_IDS,
    FTC_ASSET_SHA256,
    FTC_DOCUMENT_ID,
    FTC_PAGE_ID,
    seed_federal_register_control,
)
from sourcery.config import get_settings
from sourcery.database import Database
from sourcery.models import Asset, Capture, Case, Document, Finding, Job, Page, ProcessingRun, Source
from sourcery.repository import Repository


@pytest.fixture
def seeded_page(database):
    with database.session() as session:
        case = Case(
            id="case_ocr_schema",
            slug="ocr-schema",
            name="OCR schema",
            purpose="Exercise page-level OCR lineage.",
            research_questions=[],
            source_policy={},
        )
        source = Source(
            id="source_ocr_schema",
            case_id=case.id,
            name="OCR source",
            publisher="Test publisher",
            source_page_url="https://example.test/ocr",
        )
        capture = Capture(
            id="capture_ocr_schema",
            case_id=case.id,
            source_id=source.id,
            url="https://example.test/ocr.pdf",
            collector="test",
            outcome="succeeded",
            completed_at=datetime.now(timezone.utc),
        )
        asset = Asset(
            sha256="a" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path="sha256/aa/test.pdf",
        )
        document = Document(
            id="document_ocr_schema",
            case_id=case.id,
            source_id=source.id,
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="OCR fixture",
        )
        page = Page(
            id="page_ocr_schema",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="Native fixture text",
            quality_status="native_searchable",
            char_count=19,
        )
        for record in (case, source, capture, asset, document, page):
            session.add(record)
            session.flush()
    return page


def test_page_projection_defaults(database):
    columns = inspect(database.engine).get_columns("pages")
    assert {column["name"] for column in columns} >= {
        "native_text",
        "ocr_text",
        "search_text_source",
        "quality_status",
        "ocr_confidence",
        "quality_signals",
        "ocr_artifact_path",
        "updated_at",
    }


def test_processing_run_can_belong_to_page(database, seeded_page):
    with database.session() as session:
        run = ProcessingRun(
            id="run_page",
            document_id=seeded_page.document_id,
            page_id=seeded_page.id,
            tool="tesseract",
            version="5.5.0",
            configuration={},
            metrics={"confidence": 91.0},
            artifacts={"relative_path": "ocr/path"},
            outcome="succeeded",
            warnings=[],
        )
        session.add(run)
    assert run.page_id == seeded_page.id


def test_native_extraction_sets_projection_and_compatibility_alias(database, seeded_page):
    repository = Repository(database)

    pages = repository.store_extraction(
        seeded_page.document_id,
        pages=[{"page_number": 1, "source_label": "1", "text": "Replacement native text"}],
        tool="pypdf",
        version="6.14.2",
        configuration={},
        warnings=[],
    )
    page = repository.get_page(pages[0]["id"])

    assert page["native_text"] == "Replacement native text"
    assert page["search_text_source"] == "native"
    assert page["quality_status"] == "native_searchable"
    assert page["extraction_status"] == page["quality_status"]


def test_page_quality_status_constraint_allows_exactly_seven_states(database):
    constraints = inspect(database.engine).get_check_constraints("pages")
    quality_constraint = next(
        constraint for constraint in constraints if constraint["name"] == "ck_pages_quality_status"
    )

    for status in (
        "unclassified",
        "native_searchable",
        "blank",
        "ocr_pending",
        "ocr_searchable",
        "ocr_quarantined",
        "ocr_failed",
    ):
        assert f"'{status}'" in quality_constraint["sqltext"]
    assert "searchable'" not in quality_constraint["sqltext"].replace("native_searchable'", "").replace(
        "ocr_searchable'", ""
    )


def _migration_database_url(purpose: str = "migration") -> tuple[str, str]:
    application_url = make_url(os.environ["SOURCERY_TEST_DATABASE_URL"])
    database_name = f"sourcery_ocr_{purpose}_{os.getpid()}_test"
    assert database_name.endswith("_test")
    return application_url.set(database=database_name).render_as_string(hide_password=False), database_name


@pytest.fixture
def blank_database(monkeypatch):
    database_url, database_name = _migration_database_url("bootstrap")
    test_url = make_url(database_url)
    admin_engine = create_engine(test_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
        connection.exec_driver_sql(f'CREATE DATABASE "{database_name}"')

    engine = create_engine(database_url)
    monkeypatch.setenv("SOURCERY_DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    try:
        yield engine, config
    finally:
        engine.dispose()
        with admin_engine.connect() as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
        admin_engine.dispose()
        get_settings.cache_clear()


@pytest.fixture
def m0_database(monkeypatch):
    database_url, database_name = _migration_database_url()
    test_url = make_url(database_url)
    admin_engine = create_engine(test_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
        connection.exec_driver_sql(f'CREATE DATABASE "{database_name}"')

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE documents (
                    id VARCHAR(64) PRIMARY KEY
                );
                CREATE TABLE pages (
                    id VARCHAR(64) PRIMARY KEY,
                    document_id VARCHAR(64) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    page_number INTEGER NOT NULL,
                    source_label VARCHAR(80) NOT NULL,
                    text TEXT NOT NULL DEFAULT '',
                    extraction_status VARCHAR(40) NOT NULL,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                CREATE TABLE passages (
                    id VARCHAR(64) PRIMARY KEY,
                    text TEXT NOT NULL
                );
                CREATE TABLE processing_runs (
                    id VARCHAR(64) PRIMARY KEY,
                    document_id VARCHAR(64) NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    tool VARCHAR(120) NOT NULL,
                    version VARCHAR(80) NOT NULL,
                    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
                    outcome VARCHAR(40) NOT NULL,
                    warnings JSONB NOT NULL DEFAULT '[]'::jsonb,
                    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    completed_at TIMESTAMPTZ
                );
                INSERT INTO documents (id) VALUES ('document_m0');
                INSERT INTO pages (
                    id, document_id, page_number, source_label, text,
                    extraction_status, char_count
                ) VALUES
                    ('page_searchable', 'document_m0', 1, '1', 'Stable native text', 'searchable', 18),
                    ('page_empty', 'document_m0', 2, '2', '', 'empty_needs_ocr', 0);
                INSERT INTO passages (id, text) VALUES ('passage_m0', 'Stable native text');
                """
            )
        )

    monkeypatch.setenv("SOURCERY_DATABASE_URL", database_url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    command.stamp(config, "0006_document_title_text")
    try:
        yield engine, config
    finally:
        engine.dispose()
        with admin_engine.connect() as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{database_name}" WITH (FORCE)')
        admin_engine.dispose()
        get_settings.cache_clear()


def test_blank_database_upgrades_to_head_and_enables_pg_trgm(blank_database):
    engine, config = blank_database

    command.upgrade(config, "head")

    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        extension_exists = connection.scalar(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
        )
        trigram_index_exists = connection.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_indexes "
                "WHERE schemaname = current_schema() AND indexname = 'ix_passages_text_trgm')"
            )
        )

    assert revision == "0011_m1_investigation_spine"
    assert extension_exists is True
    assert trigram_index_exists is True


def test_alembic_config_uses_supported_os_path_separator():
    assert Config("alembic.ini").get_main_option("path_separator") == "os"


def test_migration_backfills_native_projection_and_trigram_index(m0_database):
    engine, config = m0_database

    command.upgrade(config, "0007_selective_ocr")

    page_constraints = {
        constraint["name"]: constraint["sqltext"]
        for constraint in inspect(engine).get_check_constraints("pages")
    }
    processing_columns = {
        column["name"] for column in inspect(engine).get_columns("processing_runs")
    }
    processing_foreign_keys = inspect(engine).get_foreign_keys("processing_runs")
    with engine.connect() as connection:
        pages = connection.execute(
            text(
                "SELECT id, native_text, search_text_source, quality_status, quality_signals "
                "FROM pages ORDER BY page_number"
            )
        ).mappings().all()
        index_definition = connection.scalar(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE schemaname = current_schema() AND indexname = 'ix_passages_text_trgm'"
            )
        )

    assert pages == [
        {
            "id": "page_searchable",
            "native_text": "Stable native text",
            "search_text_source": "native",
            "quality_status": "native_searchable",
            "quality_signals": {},
        },
        {
            "id": "page_empty",
            "native_text": "",
            "search_text_source": "none",
            "quality_status": "unclassified",
            "quality_signals": {},
        },
    ]
    assert index_definition is not None
    assert "USING gin" in index_definition
    assert "gin_trgm_ops" in index_definition
    assert "ck_pages_quality_status" in page_constraints
    assert processing_columns >= {"page_id", "metrics", "artifacts"}
    assert any(
        constraint["constrained_columns"] == ["page_id"]
        and constraint["referred_table"] == "pages"
        for constraint in processing_foreign_keys
    )


def test_migration_downgrade_restores_legacy_statuses_and_keeps_extension(m0_database):
    engine, config = m0_database
    command.upgrade(config, "0007_selective_ocr")
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE pages SET quality_status = 'native_searchable' "
                "WHERE id = 'page_searchable'; "
                "UPDATE pages SET quality_status = 'ocr_searchable' "
                "WHERE id = 'page_empty'; "
                "INSERT INTO pages ("
                "id, document_id, page_number, source_label, text, quality_status, updated_at"
                ") VALUES "
                "('page_unclassified', 'document_m0', 3, '3', '', 'unclassified', now()), "
                "('page_blank', 'document_m0', 4, '4', '', 'blank', now()), "
                "('page_pending', 'document_m0', 5, '5', '', 'ocr_pending', now()), "
                "('page_quarantined', 'document_m0', 6, '6', '', 'ocr_quarantined', now()), "
                "('page_failed', 'document_m0', 7, '7', '', 'ocr_failed', now())"
            )
        )

    command.downgrade(config, "0006_document_title_text")

    columns = {column["name"] for column in inspect(engine).get_columns("pages")}
    with engine.connect() as connection:
        statuses = dict(
            connection.execute(text("SELECT id, extraction_status FROM pages")).all()
        )
        extension_exists = connection.scalar(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
        )
        trigram_index_exists = connection.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_indexes "
                "WHERE schemaname = current_schema() AND indexname = 'ix_passages_text_trgm')"
            )
        )

    assert "quality_status" not in columns
    assert "extraction_status" in columns
    assert statuses == {
        "page_searchable": "searchable",
        "page_empty": "searchable",
        "page_unclassified": "empty_needs_ocr",
        "page_blank": "empty_needs_ocr",
        "page_pending": "empty_needs_ocr",
        "page_quarantined": "empty_needs_ocr",
        "page_failed": "empty_needs_ocr",
    }
    assert extension_exists is True
    assert trigram_index_exists is False


def test_m1_migration_is_additive_from_a_populated_0010_schema(blank_database):
    engine, config = blank_database
    command.upgrade(config, "0010_collection_scout")
    legacy_database = Database(engine.url.render_as_string(hide_password=False))
    repository = Repository(legacy_database, base_url="http://sourcery.test")
    control = seed_federal_register_control(legacy_database, base_url="http://sourcery.test")

    receipt_locations = {
        "processing_run": ("processing_runs", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["processing_run"]),
        "corkboard": ("corkboards", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["corkboard"]),
        "edge": ("corkboard_edges", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["edge"]),
        "edge_proposal": ("edge_revision_proposals", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["edge_proposal"]),
        "edge_decision": ("edge_revision_decisions", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["edge_decision"]),
        "edge_evidence": ("edge_evidence_refs", "edgeevidence_federal_register_control"),
        "thread_pull": ("thread_pulls", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["thread_pull"]),
        "thread_watch": ("thread_watches", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["thread_watch"]),
        "thread_watch_run": ("thread_watch_runs", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["thread_watch_run"]),
        "source_feed": ("source_feeds", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["source_feed"]),
        "scout_watch": ("source_scout_watches", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["scout_watch"]),
        "collection_proposal": ("collection_proposals", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["collection_proposal"]),
        "job": ("jobs", FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["job"]),
        "finding_recheck_proposal": (
            "finding_recheck_proposals",
            FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["finding_recheck_proposal"],
        ),
        "finding_recheck_decision": (
            "finding_recheck_decisions",
            FEDERAL_REGISTER_LEGACY_RECEIPT_IDS["finding_recheck_decision"],
        ),
        "finding_recheck_evidence": ("finding_recheck_evidence_refs", "findingrecheckevidence_federal_register_control"),
    }

    def snapshot_legacy_values(connection):
        return {
            "case": connection.execute(
                text(
                    "SELECT id, slug, name, purpose, research_questions, source_policy "
                    "FROM cases WHERE id = :case_id"
                ),
                {"case_id": FEDERAL_REGISTER_CASE_ID},
            ).mappings().all(),
            "pages": connection.execute(
                text(
                    "SELECT id, document_id, source_label, text, native_text, quality_status "
                    "FROM pages WHERE id IN (:fda_page, :ftc_page) ORDER BY id"
                ),
                {"fda_page": FDA_PAGE_ID, "ftc_page": FTC_PAGE_ID},
            ).mappings().all(),
            "documents": connection.execute(
                text(
                    "SELECT id, capture_id, asset_sha256, title, status, page_count "
                    "FROM documents WHERE id IN (:fda_document, :ftc_document) ORDER BY id"
                ),
                {"fda_document": FDA_DOCUMENT_ID, "ftc_document": FTC_DOCUMENT_ID},
            ).mappings().all(),
            "finding": connection.execute(
                text(
                    "SELECT id, content, path, status, citations, current_assessment, updated_at "
                    "FROM findings WHERE id = :finding_id"
                ),
                {"finding_id": FEDERAL_REGISTER_FINDING_ID},
            ).mappings().all(),
            "assets": connection.execute(
                text(
                    "SELECT sha256, storage_path, byte_size, media_type FROM assets "
                    "WHERE sha256 IN (:fda_asset, :ftc_asset) ORDER BY sha256"
                ),
                {"fda_asset": FDA_ASSET_SHA256, "ftc_asset": FTC_ASSET_SHA256},
            ).mappings().all(),
            "receipts": {
                key: dict(
                    connection.execute(
                        text(f'SELECT * FROM "{table}" WHERE id = :record_id'),
                        {"record_id": record_id},
                    ).mappings().one()
                )
                for key, (table, record_id) in receipt_locations.items()
            },
            "coverage": repository.get_case_coverage(FEDERAL_REGISTER_CASE_ID),
            "fda_search": repository.search_exact(
                case_id=FEDERAL_REGISTER_CASE_ID,
                phrase="lifecycle and marketing-submission recommendations",
                limit=5,
            ),
            "ftc_search": repository.search_exact(
                case_id=FEDERAL_REGISTER_CASE_ID,
                phrase="competent and reliable evidence for automated accessibility compliance claims",
                limit=5,
            ),
            "finding_bytes": control.finding_path.read_bytes(),
        }

    with engine.connect() as connection:
        legacy_tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
        legacy_counts = {
            table: connection.scalar(text(f'SELECT count(*) FROM "{table}"'))
            for table in legacy_tables
        }
        legacy_values = snapshot_legacy_values(connection)

    assert [result["page_id"] for result in legacy_values["fda_search"]] == [FDA_PAGE_ID]
    assert [result["page_id"] for result in legacy_values["ftc_search"]] == [FTC_PAGE_ID]
    assert sha256(legacy_values["finding_bytes"]).hexdigest() == (
        "ea0fbdbfaa722b3d08554abfb3873919a12a69ed3e125a4f33d0dd73a325148a"
    )

    command.upgrade(config, "0011_m1_investigation_spine")
    inspector = inspect(engine)
    m1_tables = {
        "case_sections",
        "threads",
        "thread_relations",
        "thread_current_reads",
        "thread_current_read_refs",
        "resolutions",
        "thread_state_changes",
        "finding_contributions",
    }
    check_names = {
        "case_sections": {"ck_case_sections_title_nonblank", "ck_case_sections_display_order"},
        "threads": {
            "ck_threads_not_self_parent",
            "ck_threads_inquiry_nonblank",
            "ck_threads_title_nonblank",
            "ck_threads_state",
            "ck_threads_display_order",
        },
        "thread_relations": {
            "ck_thread_relations_distinct",
            "ck_thread_relations_type",
            "ck_thread_relations_rationale_nonblank",
            "ck_thread_relations_created_by_nonblank",
            "ck_thread_relations_retirement_fields",
        },
        "thread_current_reads": {
            "ck_thread_current_reads_revision_number",
            "ck_thread_current_reads_assessment_nonblank",
            "ck_thread_current_reads_change_reason_nonblank",
            "ck_thread_current_reads_actor_nonblank",
        },
        "thread_current_read_refs": {
            "ck_thread_current_read_refs_exactly_one_target",
            "ck_thread_current_read_refs_note_nonblank",
            "ck_thread_current_read_refs_display_order",
        },
        "resolutions": {
            "ck_resolutions_revision_number",
            "ck_resolutions_supersession_fields",
            "ck_resolutions_statement_nonblank",
            "ck_resolutions_stop_reason_nonblank",
            "ck_resolutions_accepted_by_nonblank",
        },
        "thread_state_changes": {
            "ck_thread_state_changes_number",
            "ck_thread_state_changes_prior_state",
            "ck_thread_state_changes_new_state",
            "ck_thread_state_changes_not_same",
            "ck_thread_state_changes_initial",
            "ck_thread_state_changes_waiting_fields",
            "ck_thread_state_changes_resolution",
            "ck_thread_state_changes_reason_nonblank",
            "ck_thread_state_changes_actor_nonblank",
        },
        "finding_contributions": {
            "ck_finding_contributions_display_order",
            "ck_finding_contributions_note_nonblank",
            "ck_finding_contributions_created_by_nonblank",
            "ck_finding_contributions_withdrawal_fields",
        },
    }
    index_names = {
        "case_sections": {"ix_case_sections_case_order"},
        "threads": {
            "ix_threads_case_state_updated",
            "ix_threads_case_section_order",
            "ix_threads_case_parent_order",
        },
        "thread_relations": {
            "ix_thread_relations_source_thread_id",
            "ix_thread_relations_target_thread_id",
            "uq_thread_relations_active_identity",
        },
        "thread_current_reads": {"ix_thread_current_reads_thread_revision"},
        "thread_current_read_refs": {
            "uq_thread_current_read_refs_page",
            "uq_thread_current_read_refs_finding",
            "ix_thread_current_read_refs_order",
        },
        "resolutions": {"ix_resolutions_thread_revision"},
        "thread_state_changes": {"ix_thread_state_changes_thread_number"},
        "finding_contributions": {
            "uq_finding_contributions_active_thread",
            "uq_finding_contributions_active_resolution",
            "ix_finding_contributions_finding_order",
            "ix_finding_contributions_thread_id",
        },
    }

    assert m1_tables.issubset(set(inspector.get_table_names()))
    for table in m1_tables:
        assert inspector.get_columns(table)
        assert check_names[table].issubset(
            {constraint["name"] for constraint in inspector.get_check_constraints(table)}
        )
        assert index_names[table].issubset({index["name"] for index in inspector.get_indexes(table)})
        with engine.connect() as connection:
            assert connection.scalar(text(f'SELECT count(*) FROM "{table}"')) == 0
    foreign_key_names = {
        foreign_key["name"]
        for table in ("threads", "thread_relations", "resolutions", "thread_state_changes", "finding_contributions")
        for foreign_key in inspector.get_foreign_keys(table)
    }
    assert {
        "fk_threads_case_section",
        "fk_threads_case_parent",
        "fk_thread_relations_case_source",
        "fk_thread_relations_case_target",
        "fk_resolutions_thread_basis_read",
        "fk_resolutions_thread_supersedes",
        "fk_thread_state_changes_thread_resolution",
        "fk_finding_contributions_thread_resolution",
    }.issubset(foreign_key_names)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0011_m1_investigation_spine"
        assert {
            table: connection.scalar(text(f'SELECT count(*) FROM "{table}"'))
            for table in legacy_tables
        } == legacy_counts
        assert snapshot_legacy_values(connection) == legacy_values

    command.downgrade(config, "0010_collection_scout")
    assert not (m1_tables & set(inspect(engine).get_table_names()))
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0010_collection_scout"
        assert {
            table: connection.scalar(text(f'SELECT count(*) FROM "{table}"'))
            for table in legacy_tables
        } == legacy_counts
        assert snapshot_legacy_values(connection) == legacy_values
