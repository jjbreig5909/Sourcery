import hashlib
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from sourcery.jobs import JobQueue
from sourcery.models import Asset, Capture, Case, Document, Job, Page, Passage, ProcessingRun, Source
from sourcery.ocr import OcrEngineError, OcrProfile, OcrResult
from sourcery.ocr_artifacts import ArtifactReceipt, OcrArtifactIntegrityError
from sourcery.repository import Repository
from sourcery.worker import Worker


NOW = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)


class FakeRunner:
    def __init__(self, result=None, error=None):
        self.profile = OcrProfile()
        self.result = result
        self.error = error
        self.calls = []

    def run(self, pdf_path, page_number):
        self.calls.append((pdf_path, page_number))
        if self.error:
            raise self.error
        return self.result


class FakeArtifactStore:
    def __init__(self, receipt=None, error=None):
        self.receipt = receipt or ArtifactReceipt(
            relative_path="ocr/fixture/page-0001/profile",
            text_sha256="b" * 64,
            tsv_sha256="c" * 64,
            receipt_sha256="d" * 64,
        )
        self.error = error

    def publish(self, asset_sha256, page_number, profile, result):
        if self.error:
            raise self.error
        return self.receipt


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
def pending_page(database, tmp_path):
    storage_body = b"%PDF-fixture"
    digest = hashlib.sha256(storage_body).hexdigest()
    storage_path = f"sha256/{digest[:2]}/{digest[2:4]}/{digest}.pdf"
    raw_path = tmp_path / "raw" / storage_path
    raw_path.parent.mkdir(parents=True)
    raw_path.write_bytes(storage_body)
    with database.session() as session:
        case = Case(
            id="case_ocr_worker",
            slug="ocr-worker",
            name="OCR worker",
            purpose="Exercise durable OCR worker dispatch.",
            research_questions=[],
            source_policy={},
        )
        source = Source(
            id="source_ocr_worker",
            case_id=case.id,
            name="OCR source",
            publisher="Test publisher",
            source_page_url="https://example.test/ocr",
        )
        capture = Capture(
            id="capture_ocr_worker",
            case_id=case.id,
            source_id=source.id,
            url="https://example.test/ocr.pdf",
            collector="test",
            outcome="succeeded",
            completed_at=datetime.now(timezone.utc),
        )
        asset = Asset(
            sha256=digest,
            byte_size=len(storage_body),
            media_type="application/pdf",
            storage_path=storage_path,
        )
        document = Document(
            id="document_ocr_worker",
            case_id=case.id,
            source_id=source.id,
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="OCR fixture",
            status="processed",
            page_count=1,
        )
        page = Page(
            id="page_ocr_worker",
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
    return {
        "id": page.id,
        "case_id": case.id,
        "source_id": source.id,
        "raw_dir": tmp_path / "raw",
    }


@pytest.fixture
def queue(database):
    return JobQueue(database)


def _worker(queue, repository, pending_page, runner, *, artifact_store=None, worker_id="worker-fixture"):
    return Worker(
        queue=queue,
        repository=repository,
        intake=None,
        extractor=None,
        connector=None,
        ocr_runner=runner,
        ocr_artifact_store=artifact_store or FakeArtifactStore(),
        raw_dir=pending_page["raw_dir"],
        worker_id=worker_id,
        lease_seconds=300,
    )


def _enqueue(database, queue, pending_page, profile_hash):
    job = queue.enqueue_ocr_page(
        page_id=pending_page["id"],
        case_id=pending_page["case_id"],
        source_id=pending_page["source_id"],
        profile_hash=profile_hash,
        reason="suspect_embedded_text",
    )
    make_available_for_test(database, job["id"])
    return job


def make_available_for_test(database, job_id):
    with database.session() as session:
        job = session.get(Job, job_id)
        job.available_at = NOW


def set_attempts_for_test(database, job_id, attempts):
    with database.session() as session:
        job = session.get(Job, job_id)
        job.attempts = attempts


def test_retry_keeps_page_pending_until_terminal(database, queue, pending_page):
    repository = Repository(database)
    failing_runner = FakeRunner(error=OcrEngineError("ocr_engine_error", "fixture failure"))
    worker = _worker(queue, repository, pending_page, failing_runner)
    job = _enqueue(database, queue, pending_page, failing_runner.profile.profile_hash)

    first = worker.run_once(now=NOW)
    assert first["state"] == "queued"
    assert worker.repository.get_page(pending_page["id"])["quality_status"] == "ocr_pending"

    make_available_for_test(database, first["id"])
    set_attempts_for_test(database, first["id"], job["max_attempts"] - 1)
    final = worker.run_once(now=NOW)

    assert final["state"] == "failed"
    assert worker.repository.get_page(pending_page["id"])["quality_status"] == "ocr_failed"


def test_expired_ocr_lease_is_recovered_once_and_persisted_once(database, queue, pending_page, ocr_result):
    repository = Repository(database)
    runner = FakeRunner(result=ocr_result)
    first_worker = _worker(queue, repository, pending_page, runner)
    second_worker = _worker(queue, repository, pending_page, runner, worker_id="recovery-worker")
    job = _enqueue(database, queue, pending_page, runner.profile.profile_hash)

    claimed = queue.claim(worker_id=first_worker.worker_id, lease_seconds=300, now=NOW)
    assert claimed["id"] == job["id"]
    completed = second_worker.run_once(now=NOW + timedelta(seconds=301))

    with database.session() as session:
        passage_count = session.scalar(
            select(func.count()).select_from(Passage).where(Passage.page_id == pending_page["id"])
        )
        page_count = session.scalar(select(func.count()).select_from(Page))
        success_count = session.scalar(
            select(func.count())
            .select_from(ProcessingRun)
            .where(ProcessingRun.page_id == pending_page["id"], ProcessingRun.outcome == "succeeded")
        )
    page = repository.get_page(pending_page["id"])
    assert completed["state"] == "succeeded"
    assert completed["attempts"] == 2
    assert completed["result"] == {
        "outcome": "ocr_processed",
        "page_id": pending_page["id"],
        "quality_status": "ocr_searchable",
        "ocr_artifact_path": "ocr/fixture/page-0001/profile",
    }
    assert completed["completed_at"] is not None
    assert completed["lease_owner"] is None
    assert completed["leased_at"] is None
    assert completed["leased_until"] is None
    assert page["quality_status"] == "ocr_searchable"
    assert page_count == 1
    assert passage_count == 1
    assert success_count == 1


def test_expired_final_ocr_lease_marks_page_failed(database, queue, pending_page, ocr_result):
    repository = Repository(database)
    runner = FakeRunner(result=ocr_result)
    worker = _worker(queue, repository, pending_page, runner)
    job = _enqueue(database, queue, pending_page, runner.profile.profile_hash)

    claimed = queue.claim(worker_id="crashed-worker", lease_seconds=300, now=NOW)
    set_attempts_for_test(database, claimed["id"], job["max_attempts"])

    assert worker.run_once(now=NOW + timedelta(seconds=301)) is None

    with database.session() as session:
        terminal_job = session.get(Job, job["id"])
    assert terminal_job.state == "failed"
    page = repository.get_page(pending_page["id"])
    assert page["quality_status"] == "ocr_failed"
    assert page["quality_signals"]["ocr_terminal_warning"] == "ocr_engine_error"


def test_terminal_ocr_failure_updates_job_and_page_in_one_repository_boundary(
    database, queue, pending_page
):
    repository = Repository(database)
    job = _enqueue(database, queue, pending_page, OcrProfile().profile_hash)
    claimed = queue.claim(worker_id="worker-fixture", lease_seconds=300, now=NOW)
    set_attempts_for_test(database, claimed["id"], job["max_attempts"])

    terminal = repository.fail_ocr_job(
        claimed["id"],
        worker_id="worker-fixture",
        error="fixture final failure",
        warning_code="ocr_engine_error",
        now=NOW,
    )

    assert terminal["state"] == "failed"
    page = repository.get_page(pending_page["id"])
    assert page["quality_status"] == "ocr_failed"
    assert page["quality_signals"]["ocr_terminal_warning"] == "ocr_engine_error"


def test_unexpected_ocr_runner_failure_records_one_timed_attempt(database, queue, pending_page):
    repository = Repository(database)
    runner = FakeRunner(error=IndexError("page fixture failure"))
    worker = _worker(queue, repository, pending_page, runner)
    _enqueue(database, queue, pending_page, runner.profile.profile_hash)

    assert worker.run_once(now=NOW)["state"] == "queued"

    with database.session() as session:
        runs = session.scalars(
            select(ProcessingRun).where(ProcessingRun.page_id == pending_page["id"])
        ).all()
    assert len(runs) == 1
    assert runs[0].outcome == "failed"
    assert runs[0].warnings[0] == "ocr_engine_error"
    assert runs[0].started_at < runs[0].completed_at


def test_ocr_profile_validation_does_not_record_an_attempt(database, queue, pending_page, ocr_result):
    repository = Repository(database)
    runner = FakeRunner(result=ocr_result)
    worker = _worker(queue, repository, pending_page, runner)
    _enqueue(database, queue, pending_page, "different-profile")

    assert worker.run_once(now=NOW)["state"] == "queued"

    with database.session() as session:
        runs = session.scalars(
            select(ProcessingRun).where(ProcessingRun.page_id == pending_page["id"])
        ).all()
    assert runs == []
    assert runner.calls == []


def test_final_profile_validation_failure_uses_engine_error(database, queue, pending_page, ocr_result):
    repository = Repository(database)
    runner = FakeRunner(result=ocr_result)
    worker = _worker(queue, repository, pending_page, runner)
    job = _enqueue(database, queue, pending_page, "different-profile")
    set_attempts_for_test(database, job["id"], job["max_attempts"] - 1)

    assert worker.run_once(now=NOW)["state"] == "failed"
    page = repository.get_page(pending_page["id"])
    assert page["quality_signals"]["ocr_terminal_warning"] == "ocr_engine_error"


def test_runner_filesystem_error_uses_engine_error(database, queue, pending_page):
    repository = Repository(database)
    runner = FakeRunner(error=FileNotFoundError("renderer input disappeared"))
    worker = _worker(queue, repository, pending_page, runner)
    _enqueue(database, queue, pending_page, runner.profile.profile_hash)

    assert worker.run_once(now=NOW)["state"] == "queued"

    with database.session() as session:
        run = session.scalar(select(ProcessingRun).where(ProcessingRun.page_id == pending_page["id"]))
    assert run.warnings[0] == "ocr_engine_error"


@pytest.mark.parametrize(
    ("error", "expected_code"),
    [
        (OcrArtifactIntegrityError("receipt conflict"), "ocr_artifact_integrity"),
        (FileNotFoundError("artifact root unavailable"), "ocr_artifact_missing"),
    ],
)
def test_artifact_failures_use_approved_codes(database, queue, pending_page, ocr_result, error, expected_code):
    repository = Repository(database)
    runner = FakeRunner(result=ocr_result)
    worker = _worker(
        queue,
        repository,
        pending_page,
        runner,
        artifact_store=FakeArtifactStore(error=error),
    )
    _enqueue(database, queue, pending_page, runner.profile.profile_hash)

    assert worker.run_once(now=NOW)["state"] == "queued"

    with database.session() as session:
        run = session.scalar(select(ProcessingRun).where(ProcessingRun.page_id == pending_page["id"]))
    assert run.warnings[0] == expected_code
