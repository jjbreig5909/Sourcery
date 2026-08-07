import os
from datetime import datetime, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from sourcery.config import get_settings
from sourcery.models import Asset, Capture, Case, Document, Page, ProcessingRun, Source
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

    assert revision == "0010_collection_scout"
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
