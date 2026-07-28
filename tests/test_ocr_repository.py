from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, func, select

from sourcery.jobs import JobQueue, LeaseLost
from sourcery.models import Asset, Capture, Case, Document, Job, Page, Passage, ProcessingRun, Source
from sourcery.ocr import OcrResult
from sourcery.ocr_artifacts import ArtifactReceipt
from sourcery.repository import Repository


JOB_NOW = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def repository(database):
    return Repository(database, base_url="http://sourcery.test")


@pytest.fixture
def pending_page(database):
    with database.session() as session:
        case = Case(
            id="case_ocr_persistence",
            slug="ocr-persistence",
            name="OCR persistence",
            purpose="Exercise durable OCR projections.",
            research_questions=[],
            source_policy={},
        )
        source = Source(
            id="source_ocr_persistence",
            case_id=case.id,
            name="OCR source",
            publisher="Test publisher",
            source_page_url="https://example.test/ocr",
        )
        capture = Capture(
            id="capture_ocr_persistence",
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
            storage_path="sha256/aa/bb/" + "a" * 64 + ".pdf",
        )
        document = Document(
            id="document_ocr_persistence",
            case_id=case.id,
            source_id=source.id,
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="OCR fixture",
            status="processed",
            page_count=1,
        )
        page = Page(
            id="page_ocr_persistence",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="",
            native_text="",
            search_text_source="none",
            quality_status="ocr_pending",
            char_count=0,
        )
        session.add_all((case, source, asset))
        session.flush()
        session.add(capture)
        session.flush()
        session.add(document)
        session.flush()
        session.add(page)
    return page


@pytest.fixture
def leased_ocr_job(database, pending_page):
    queue = JobQueue(database)
    job = queue.enqueue_ocr_page(
        page_id=pending_page.id,
        case_id="case_ocr_persistence",
        source_id="source_ocr_persistence",
        profile_hash="profile-fixture",
        reason="suspect_embedded_text",
    )
    with database.session() as session:
        session.get(Job, job["id"]).available_at = JOB_NOW
    return queue.claim(worker_id="repository-worker", lease_seconds=300, now=JOB_NOW)


@pytest.fixture
def ocr_result():
    return OcrResult(
        text="Frontier evidence makes this page searchable.",
        tsv="fixture-tsv",
        confidence=91.4,
        word_count=6,
        alphanumeric_characters=37,
        status="ocr_searchable",
        warnings=(),
        engine="tesseract",
        engine_version="5.5.0",
    )


@pytest.fixture
def quarantined_result():
    return OcrResult(
        text="quarantineonlytoken weak OCR layer",
        tsv="fixture-tsv",
        confidence=52.0,
        word_count=5,
        alphanumeric_characters=31,
        status="ocr_quarantined",
        warnings=("ocr_low_confidence",),
        engine="tesseract",
        engine_version="5.5.0",
    )


@pytest.fixture
def receipt():
    return ArtifactReceipt(
        relative_path="ocr/aa/" + "a" * 64 + "/page-0001/profile",
        text_sha256="b" * 64,
        tsv_sha256="c" * 64,
        receipt_sha256="d" * 64,
    )


def _configuration():
    return {"profile_hash": "profile-fixture", "language": "eng"}


@pytest.fixture
def two_page_lineage(database):
    started_at = datetime(2026, 7, 18, 10, 0, tzinfo=timezone.utc)
    with database.session() as session:
        case = Case(
            id="case_page_lineage",
            slug="page-lineage",
            name="Page lineage",
            purpose="Verify page-scoped Lightbox receipts.",
            research_questions=[],
            source_policy={},
        )
        source = Source(
            id="source_page_lineage",
            case_id=case.id,
            name="Lineage source",
            publisher="Test publisher",
            source_page_url="https://example.test/lineage",
        )
        asset = Asset(
            sha256="e" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path="sha256/ee/ee/" + "e" * 64 + ".pdf",
        )
        capture = Capture(
            id="capture_page_lineage",
            case_id=case.id,
            source_id=source.id,
            url="https://example.test/lineage.pdf",
            collector="test",
            outcome="succeeded",
            completed_at=started_at,
        )
        document = Document(
            id="document_page_lineage",
            case_id=case.id,
            source_id=source.id,
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="Two-page lineage fixture",
            status="processed",
            page_count=2,
        )
        first_page = Page(
            id="page_lineage_one",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="Page one OCR text",
            native_text="",
            search_text_source="ocr",
            quality_status="ocr_searchable",
            ocr_artifact_path="ocr/page-one",
            char_count=17,
        )
        second_page = Page(
            id="page_lineage_two",
            document_id=document.id,
            page_number=2,
            source_label="2",
            text="",
            native_text="",
            search_text_source="none",
            quality_status="ocr_failed",
            quality_signals={"ocr_terminal_warning": "ocr_artifact_integrity"},
            char_count=0,
        )
        session.add_all((case, source, asset))
        session.flush()
        session.add(capture)
        session.flush()
        session.add_all((document, first_page, second_page))
        session.flush()
        session.add_all((
            ProcessingRun(
                id="run_lineage_native",
                document_id=document.id,
                page_id=None,
                tool="pypdf",
                version="6.14.2",
                configuration={"extractor": "native-v1"},
                metrics={"page_count": 2},
                artifacts={},
                outcome="succeeded",
                warnings=["ocr_engine_error"],
                started_at=started_at,
                completed_at=started_at + timedelta(minutes=1),
            ),
            ProcessingRun(
                id="run_lineage_one",
                document_id=document.id,
                page_id=first_page.id,
                tool="tesseract",
                version="5.5.0",
                configuration={
                    "profile_hash": "page-one-profile",
                    "language": "eng",
                    "render_dpi": 300,
                    "private_note": "must not reach Lightbox",
                },
                metrics={"confidence": 91.1, "word_count": 8, "private_metric": "not a receipt"},
                artifacts={"relative_path": "ocr/page-one", "receipt_sha256": "1" * 64, "private": "not a receipt"},
                outcome="succeeded",
                warnings=["ocr_low_confidence", "operator wrote a detailed warning"],
                started_at=started_at + timedelta(minutes=2),
                completed_at=started_at + timedelta(minutes=3),
            ),
            ProcessingRun(
                id="run_lineage_two",
                document_id=document.id,
                page_id=second_page.id,
                tool="tesseract",
                version="5.4.0",
                configuration={
                    "profile_hash": "page-two-profile",
                    "language": "fra",
                    "render_dpi": 400,
                },
                metrics={"confidence": 52.0, "word_count": 4},
                artifacts={"relative_path": "ocr/page-two", "receipt_sha256": "2" * 64},
                outcome="failed",
                warnings=["ocr_timeout", "operator wrote a different detailed warning"],
                started_at=started_at + timedelta(minutes=4),
                completed_at=started_at + timedelta(minutes=5),
            ),
            ProcessingRun(
                id="run_lineage_one_forced",
                document_id=document.id,
                page_id=first_page.id,
                tool="tesseract",
                version="5.6.0",
                configuration={"profile_hash": "page-one-reprocess-profile", "language": "deu", "render_dpi": 400},
                metrics={"confidence": 20.0, "word_count": 1},
                artifacts={"relative_path": "ocr/page-one-reprocess", "receipt_sha256": "3" * 64},
                outcome="failed",
                warnings=["ocr_timeout", "operator wrote a forced-reprocess detail"],
                started_at=started_at + timedelta(minutes=6),
                completed_at=started_at + timedelta(minutes=7),
            ),
        ))
    return {"first_page_id": first_page.id, "second_page_id": second_page.id}


def test_get_page_projects_only_current_page_lineage(repository, two_page_lineage):
    first = repository.get_page(two_page_lineage["first_page_id"])
    second = repository.get_page(two_page_lineage["second_page_id"])

    assert first["processing"] == [{
        "tool": "tesseract",
        "version": "5.5.0",
        "outcome": "succeeded",
        "warnings": ["ocr_low_confidence"],
        "configuration": {"profile_hash": "page-one-profile", "language": "eng", "render_dpi": 300},
        "metrics": {"confidence": 91.1, "word_count": 8},
        "artifacts": {"relative_path": "ocr/page-one", "receipt_sha256": "1" * 64},
    }]
    assert first["current_processing"] == [{
        "tool": "tesseract",
        "version": "5.6.0",
        "outcome": "failed",
        "warnings": ["ocr_timeout"],
        "configuration": {"profile_hash": "page-one-reprocess-profile", "language": "deu", "render_dpi": 400},
        "metrics": {"confidence": 20.0, "word_count": 1},
        "artifacts": {"relative_path": "ocr/page-one-reprocess", "receipt_sha256": "3" * 64},
    }]
    assert second["processing"] == [{
        "tool": "tesseract",
        "version": "5.4.0",
        "outcome": "failed",
        "warnings": ["ocr_timeout"],
        "configuration": {"profile_hash": "page-two-profile", "language": "fra", "render_dpi": 400},
        "metrics": {"confidence": 52.0, "word_count": 4},
        "artifacts": {"relative_path": "ocr/page-two", "receipt_sha256": "2" * 64},
    }]
    assert first["warning_codes"] == ["ocr_timeout"]
    assert second["warning_codes"] == ["ocr_timeout", "ocr_artifact_integrity"]


def test_get_page_falls_back_to_native_document_run_only_without_page_lineage(repository, database, two_page_lineage):
    with database.session() as session:
        session.execute(delete(ProcessingRun).where(ProcessingRun.page_id == two_page_lineage["second_page_id"]))

    page = repository.get_page(two_page_lineage["second_page_id"])

    assert page["processing"] == [{
        "tool": "pypdf",
        "version": "6.14.2",
        "outcome": "succeeded",
        "warnings": ["ocr_engine_error"],
        "configuration": {"extractor": "native-v1"},
        "metrics": {"page_count": 2},
        "artifacts": {},
    }]
    assert page["warning_codes"] == ["ocr_artifact_integrity"]


def test_document_verification_projection_bounds_pages_and_omits_processing(
    repository, two_page_lineage
):
    projection = repository.get_document_verification_projection(
        "document_page_lineage", max_pages=1
    )

    assert projection["id"] == "document_page_lineage"
    assert projection["pages"] == [{
        "id": "page_lineage_one",
        "page_number": 1,
        "quality_status": "ocr_searchable",
    }]
    assert projection["pages_truncated"] is True
    assert "processing" not in projection


def test_accepted_ocr_selects_text_and_rebuilds_one_passage(
    repository, database, pending_page, leased_ocr_job, ocr_result, receipt
):
    started_at = datetime.now(timezone.utc)
    completed = repository.record_ocr_success(
        pending_page.id,
        job_id=leased_ocr_job["id"],
        worker_id="repository-worker",
        result=ocr_result,
        receipt=receipt,
        configuration=_configuration(),
        started_at=started_at,
        completed_at=datetime.now(timezone.utc),
    )

    page = repository.get_page(pending_page.id)
    with database.session() as session:
        passage_count = session.scalar(
            select(func.count()).select_from(Passage).where(Passage.page_id == pending_page.id)
        )
    assert page["quality_status"] == "ocr_searchable"
    assert page["search_text_source"] == "ocr"
    assert page["text"] == ocr_result.text
    assert passage_count == 1
    assert repository.search(case_id=page["case_id"], query="frontier", limit=10)[0]["page_id"] == pending_page.id
    assert completed["state"] == "succeeded"
    assert completed["result"] == {
        "outcome": "ocr_processed",
        "page_id": pending_page.id,
        "quality_status": "ocr_searchable",
        "ocr_artifact_path": receipt.relative_path,
    }


def test_quarantined_ocr_is_retained_but_not_searchable(
    repository, pending_page, leased_ocr_job, quarantined_result, receipt
):
    started_at = datetime.now(timezone.utc)
    repository.record_ocr_success(
        pending_page.id,
        job_id=leased_ocr_job["id"],
        worker_id="repository-worker",
        result=quarantined_result,
        receipt=receipt,
        configuration=_configuration(),
        started_at=started_at,
        completed_at=datetime.now(timezone.utc),
    )

    page = repository.get_page(pending_page.id)
    assert page["ocr_text"] == quarantined_result.text
    assert page["text"] == ""
    assert page["search_text_source"] == "none"
    assert repository.search(case_id=page["case_id"], query="quarantineonlytoken", limit=10) == []


def test_ocr_attempt_failure_keeps_page_pending_until_terminal(repository, pending_page, database):
    started_at = datetime.now(timezone.utc)
    repository.record_ocr_attempt_failure(
        pending_page.id,
        tool="tesseract",
        version="5.5.0",
        configuration=_configuration(),
        code="ocr_engine_error",
        detail="fixture failure",
        started_at=started_at,
        completed_at=datetime.now(timezone.utc),
    )
    assert repository.get_page(pending_page.id)["quality_status"] == "ocr_pending"

    repository.mark_ocr_terminal_failure(pending_page.id, warning_code="ocr_engine_error")

    with database.session() as session:
        failed_runs = session.scalar(
            select(func.count())
            .select_from(ProcessingRun)
            .where(ProcessingRun.page_id == pending_page.id, ProcessingRun.outcome == "failed")
        )
    assert repository.get_page(pending_page.id)["quality_status"] == "ocr_failed"
    assert failed_runs == 1


def test_ocr_success_preserves_the_observed_attempt_times(
    repository, pending_page, leased_ocr_job, ocr_result, receipt, database
):
    started_at = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)
    completed_at = started_at + timedelta(seconds=4)

    repository.record_ocr_success(
        pending_page.id,
        job_id=leased_ocr_job["id"],
        worker_id="repository-worker",
        result=ocr_result,
        receipt=receipt,
        configuration=_configuration(),
        started_at=started_at,
        completed_at=completed_at,
    )

    with database.session() as session:
        run = session.scalar(select(ProcessingRun).where(ProcessingRun.page_id == pending_page.id))
    assert run.started_at == started_at
    assert run.completed_at == completed_at


def test_stale_ocr_success_cannot_override_expired_final_lease(
    repository, database, pending_page, leased_ocr_job, ocr_result, receipt
):
    with database.session() as session:
        job = session.get(Job, leased_ocr_job["id"])
        job.attempts = job.max_attempts

    recovered_at = JOB_NOW + timedelta(seconds=301)
    assert repository.recover_expired_terminal_ocr_jobs(now=recovered_at) == 1

    with pytest.raises(LeaseLost):
        repository.record_ocr_success(
            pending_page.id,
            job_id=leased_ocr_job["id"],
            worker_id="repository-worker",
            result=ocr_result,
            receipt=receipt,
            configuration=_configuration(),
            started_at=JOB_NOW,
            completed_at=recovered_at + timedelta(seconds=1),
        )

    with database.session() as session:
        job = session.get(Job, leased_ocr_job["id"])
        passage_count = session.scalar(
            select(func.count()).select_from(Passage).where(Passage.page_id == pending_page.id)
        )
        success_count = session.scalar(
            select(func.count())
            .select_from(ProcessingRun)
            .where(ProcessingRun.page_id == pending_page.id, ProcessingRun.outcome == "succeeded")
        )
    assert job.state == "failed"
    assert repository.get_page(pending_page.id)["quality_status"] == "ocr_failed"
    assert passage_count == 0
    assert success_count == 0


def test_ocr_failure_preserves_the_observed_attempt_times(repository, pending_page, database):
    started_at = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)
    completed_at = started_at + timedelta(seconds=4)

    repository.record_ocr_attempt_failure(
        pending_page.id,
        tool="tesseract",
        version="5.5.0",
        configuration=_configuration(),
        code="ocr_engine_error",
        detail="fixture failure",
        started_at=started_at,
        completed_at=completed_at,
    )

    with database.session() as session:
        run = session.scalar(select(ProcessingRun).where(ProcessingRun.page_id == pending_page.id))
    assert run.started_at == started_at
    assert run.completed_at == completed_at
