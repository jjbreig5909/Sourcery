from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select

from sourcery.federal_register import DiscoveryBatch
from sourcery.jobs import JobQueue
from sourcery.models import Job
from sourcery.repository import Repository
from sourcery.worker import Worker


NOW = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)


def _case_source(repository):
    case = repository.create_case(
        name="Worker fixture",
        purpose="Prove durable dispatch.",
        research_questions=[],
        source_policy={"approved_hosts": ["www.federalregister.gov", "www.govinfo.gov"]},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="Federal Register fixture",
        publisher="Office of the Federal Register",
        source_page_url="https://www.federalregister.gov/",
    )
    return case, source


def _configuration():
    return {
        "api_url": "https://www.federalregister.gov/api/v1/documents.json",
        "pdf_hosts": ["www.govinfo.gov"],
        "publication_date_gte": "2025-01-01",
        "publication_date_lte": "2025-01-15",
        "order": "oldest",
        "max_documents": 1000,
    }


class FakeConnector:
    def discover(self, configuration):
        assert configuration == _configuration()
        request_url = "https://www.federalregister.gov/api/v1/documents.json?page=1"
        return DiscoveryBatch(
            documents=(
                {
                    "external_id": "2025-00001",
                    "title": "First document",
                    "source_date": "2025-01-02",
                    "url": "https://www.govinfo.gov/content/pkg/FR-2025-01-02/pdf/2025-00001.pdf",
                    "referrer": "https://www.federalregister.gov/documents/2025/01/02/2025-00001/fixture",
                    "discovery_url": request_url,
                },
                {
                    "external_id": "2025-00002",
                    "title": "Second document",
                    "source_date": "2025-01-02",
                    "url": "https://www.govinfo.gov/content/pkg/FR-2025-01-02/pdf/2025-00002.pdf",
                    "referrer": "https://www.federalregister.gov/documents/2025/01/02/2025-00002/fixture",
                    "discovery_url": request_url,
                },
            ),
            request_urls=(request_url,),
            reported_count=2,
        )


class FakeRepository:
    def __init__(self, existing=None):
        self.existing = existing

    def find_document_by_url(self, case_id, url):
        return self.existing

    def recover_expired_terminal_ocr_jobs(self, *, now):
        return 0


class FakeIntake:
    def __init__(self):
        self.calls = []

    def ingest_url(self, **payload):
        self.calls.append(payload)
        return type("IntakeResult", (), {"document_id": "doc_new", "asset_sha256": "a" * 64})()


class FakeExtractor:
    def __init__(self, error=None):
        self.documents = []
        self.error = error

    def extract_document(self, document_id):
        self.documents.append(document_id)
        if self.error:
            raise self.error


def _worker(queue, repository, intake, extractor, connector=None, thread_watches=None):
    return Worker(
        queue=queue,
        repository=repository,
        intake=intake,
        extractor=extractor,
        connector=connector or FakeConnector(),
        worker_id="worker-fixture",
        lease_seconds=300,
        thread_watches=thread_watches,
    )


def test_due_feed_schedules_one_idempotent_poll_job(database):
    repository = Repository(database)
    queue = JobQueue(database)
    case, source = _case_source(repository)
    feed = queue.configure_feed(
        source_id=source["id"],
        connector="federal_register",
        configuration=_configuration(),
        poll_interval_seconds=86400,
        now=NOW,
    )

    assert queue.schedule_due_feeds(now=NOW) == 1
    assert queue.schedule_due_feeds(now=NOW) == 0

    job = queue.claim(worker_id="worker-fixture", lease_seconds=300, now=NOW)
    assert job["kind"] == "poll_federal_register"
    assert job["case_id"] == case["id"]
    assert job["source_id"] == source["id"]
    assert job["payload"] == {"feed_id": feed["feed_id"]}


def test_poll_job_enqueues_one_idempotent_job_per_document(database):
    repository = Repository(database)
    queue = JobQueue(database)
    _case, source = _case_source(repository)
    queue.configure_feed(
        source_id=source["id"],
        connector="federal_register",
        configuration=_configuration(),
        poll_interval_seconds=86400,
        now=NOW,
    )
    worker = _worker(queue, repository, FakeIntake(), FakeExtractor())

    result = worker.run_once(now=NOW)

    assert result["state"] == "succeeded"
    assert result["result"] == {
        "reported_documents": 2,
        "discovered_documents": 2,
        "enqueued_documents": 2,
        "request_urls": ["https://www.federalregister.gov/api/v1/documents.json?page=1"],
    }
    first = queue.claim(worker_id="inspector", lease_seconds=300, now=NOW)
    second = queue.claim(worker_id="inspector", lease_seconds=300, now=NOW)
    assert {first["payload"]["external_id"], second["payload"]["external_id"]} == {
        "2025-00001",
        "2025-00002",
    }
    assert first["kind"] == second["kind"] == "ingest_pdf"


def test_ingest_job_reuses_processed_document(database):
    queue = JobQueue(database)
    queue.enqueue(
        kind="ingest_pdf",
        case_id=None,
        source_id=None,
        idempotency_key="fixture:processed",
        payload={"url": "https://example.test/one.pdf"},
        now=NOW,
    )
    extractor = FakeExtractor()
    worker = _worker(queue, FakeRepository({"id": "doc_existing", "status": "processed"}), FakeIntake(), extractor)

    result = worker.run_once(now=NOW)

    assert result["result"] == {"outcome": "reused", "document_id": "doc_existing"}
    assert extractor.documents == []


def test_ingest_job_resumes_acquired_document(database):
    queue = JobQueue(database)
    queue.enqueue(
        kind="ingest_pdf",
        case_id=None,
        source_id=None,
        idempotency_key="fixture:acquired",
        payload={"url": "https://example.test/one.pdf"},
        now=NOW,
    )
    extractor = FakeExtractor()
    worker = _worker(queue, FakeRepository({"id": "doc_existing", "status": "acquired"}), FakeIntake(), extractor)

    result = worker.run_once(now=NOW)

    assert result["result"] == {"outcome": "resumed", "document_id": "doc_existing"}
    assert extractor.documents == ["doc_existing"]


def test_ingest_job_acquires_unknown_url_with_discovery_provenance(database):
    queue = JobQueue(database)
    case, source = _case_source(Repository(database))
    queue.enqueue(
        kind="ingest_pdf",
        case_id=case["id"],
        source_id=source["id"],
        idempotency_key="fixture:new",
        payload={
            "external_id": "2025-00001",
            "title": "First document",
            "source_date": "2025-01-02",
            "url": "https://www.govinfo.gov/one.pdf",
            "referrer": "https://www.federalregister.gov/documents/one",
            "discovery_url": "https://www.federalregister.gov/api/v1/documents.json",
        },
        now=NOW,
    )
    intake = FakeIntake()
    extractor = FakeExtractor()
    worker = _worker(queue, FakeRepository(), intake, extractor)

    result = worker.run_once(now=NOW)

    assert result["result"] == {
        "outcome": "ingested",
        "document_id": "doc_new",
        "asset_sha256": "a" * 64,
    }
    assert intake.calls == [{
        "case_id": case["id"],
        "source_id": source["id"],
        "url": "https://www.govinfo.gov/one.pdf",
        "title": "First document",
        "source_date": date(2025, 1, 2),
        "referrer": "https://www.federalregister.gov/documents/one",
    }]
    assert extractor.documents == ["doc_new"]


class FakeThreadWatches:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.calls = []

    def has_enabled_watches(self, case_id):
        self.calls.append(("has_enabled", case_id))
        return self.enabled

    def run_thread_watches_for_document(self, *, case_id, document_id):
        self.calls.append(("run", case_id, document_id))
        return {"document_id": document_id, "watch_runs": []}


def test_new_ingest_enqueues_one_low_priority_thread_watch_recheck_without_touching_reuse(database):
    queue = JobQueue(database)
    case, source = _case_source(Repository(database))
    watches = FakeThreadWatches()
    worker = _worker(queue, FakeRepository(), FakeIntake(), FakeExtractor(), thread_watches=watches)
    job = {
        "case_id": case["id"],
        "source_id": source["id"],
        "payload": {
            "title": "New evidence",
            "url": "https://www.govinfo.gov/new.pdf",
            "source_date": "2025-01-16",
            "referrer": "https://www.federalregister.gov/documents/new",
        },
    }

    first = worker._ingest_pdf(job)
    retry = worker._ingest_pdf(job)
    with database.session() as session:
        follow_ups = session.scalars(select(Job).where(Job.kind == "recheck_thread_watches")).all()

    assert first["thread_watch_job_created"] is True
    assert retry["thread_watch_job_created"] is False
    assert len(follow_ups) == 1
    assert follow_ups[0].priority == 5
    assert follow_ups[0].payload == {"document_id": "doc_new"}
    assert watches.calls == [("has_enabled", case["id"]), ("has_enabled", case["id"])]


@pytest.mark.parametrize("status, outcome, extracts", [("processed", "reused", []), ("acquired", "resumed", ["doc_existing"])])
def test_existing_document_retry_idempotently_repairs_a_missing_thread_watch_recheck(
    database, status, outcome, extracts
):
    queue = JobQueue(database)
    case, source = _case_source(Repository(database))
    watches = FakeThreadWatches()
    extractor = FakeExtractor()
    repository = FakeRepository(existing={"id": "doc_existing", "status": status})
    worker = _worker(queue, repository, FakeIntake(), extractor, thread_watches=watches)
    job = {
        "case_id": case["id"],
        "source_id": source["id"],
        "payload": {"url": "https://www.govinfo.gov/existing.pdf"},
    }

    first = worker._ingest_pdf(job)
    second = worker._ingest_pdf(job)
    with database.session() as session:
        follow_ups = session.scalars(select(Job).where(Job.kind == "recheck_thread_watches")).all()

    assert first["outcome"] == outcome
    assert first["thread_watch_job_created"] is True
    assert second["thread_watch_job_created"] is False
    assert len(follow_ups) == 1
    assert extractor.documents == extracts * 2


def test_thread_watch_recheck_job_dispatches_through_the_existing_lease_queue(database):
    queue = JobQueue(database)
    watches = FakeThreadWatches()
    case, source = _case_source(Repository(database))
    queue.enqueue(
        kind="recheck_thread_watches",
        case_id=case["id"],
        source_id=source["id"],
        idempotency_key=f"thread-watch:{case['id']}:doc_fixture",
        payload={"document_id": "doc_fixture"},
        now=NOW,
    )
    worker = _worker(queue, FakeRepository(), FakeIntake(), FakeExtractor(), thread_watches=watches)

    result = worker.run_once(now=NOW)

    assert result["state"] == "succeeded"
    assert result["result"] == {"document_id": "doc_fixture", "watch_runs": []}
    assert watches.calls == [("run", case["id"], "doc_fixture")]


def test_worker_records_handler_exception_for_retry(database):
    queue = JobQueue(database)
    queue.enqueue(
        kind="ingest_pdf",
        case_id=None,
        source_id=None,
        idempotency_key="fixture:failure",
        payload={"url": "https://example.test/one.pdf"},
        now=NOW,
    )
    worker = _worker(
        queue,
        FakeRepository({"id": "doc_existing", "status": "acquired"}),
        FakeIntake(),
        FakeExtractor(RuntimeError("parser failed")),
    )

    result = worker.run_once(now=NOW)

    assert result["state"] == "queued"
    assert result["attempts"] == 1
    assert result["last_error"] == "parser failed"


def test_worker_processes_higher_priority_supported_work_before_queued_ocr_job(database):
    queue = JobQueue(database)
    queue.enqueue(
        kind="ocr_page",
        case_id=None,
        source_id=None,
        idempotency_key="ocr:page_pending:profile_fixture",
        payload={
            "page_id": "page_pending",
            "profile_hash": "profile_fixture",
            "reason": "visible_content_needs_ocr",
        },
        priority=90,
        now=NOW,
    )
    queue.enqueue(
        kind="ingest_pdf",
        case_id=None,
        source_id=None,
        idempotency_key="fixture:supported-after-ocr",
        payload={"url": "https://example.test/supported.pdf"},
        priority=100,
        now=NOW,
    )
    worker = _worker(
        queue,
        FakeRepository({"id": "doc_supported", "status": "processed"}),
        FakeIntake(),
        FakeExtractor(),
    )

    result = worker.run_once(now=NOW)

    with database.session() as session:
        ocr_job = session.scalar(select(Job).where(Job.kind == "ocr_page"))
    assert result["state"] == "succeeded"
    assert result["kind"] == "ingest_pdf"
    assert ocr_job.state == "queued"
    assert ocr_job.attempts == 0
    assert ocr_job.lease_owner is None
