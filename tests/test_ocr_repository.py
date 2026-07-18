from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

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
