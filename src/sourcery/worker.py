import os
import signal
import socket
from datetime import date
from threading import Event

from sourcery.database import Database
from sourcery.extract import PdfExtractor
from sourcery.federal_register import FederalRegisterConnector
from sourcery.intake import IntakeService
from sourcery.jobs import JobQueue
from sourcery.repository import Repository


SUPPORTED_JOB_KINDS = ("poll_federal_register", "ingest_pdf")


class Worker:
    def __init__(
        self,
        *,
        queue,
        repository,
        intake,
        extractor,
        connector,
        worker_id: str,
        lease_seconds: int,
        poll_seconds: float = 2.0,
    ):
        self.queue = queue
        self.repository = repository
        self.intake = intake
        self.extractor = extractor
        self.connector = connector
        self.worker_id = worker_id
        self.lease_seconds = lease_seconds
        self.poll_seconds = poll_seconds
        self._stop = Event()

    def run_once(self, *, now=None) -> dict | None:
        self.queue.schedule_due_feeds(now=now)
        job = self.queue.claim(
            worker_id=self.worker_id,
            lease_seconds=self.lease_seconds,
            now=now,
            kinds=SUPPORTED_JOB_KINDS,
        )
        if job is None:
            return None
        try:
            result = self._dispatch(job, now=now)
        except Exception as error:
            return self.queue.fail(job["id"], worker_id=self.worker_id, error=str(error), now=now)
        return self.queue.succeed(job["id"], worker_id=self.worker_id, result=result, now=now)

    def run_forever(self) -> None:
        previous_handlers = {}

        def stop(_signal_number, _frame):
            self._stop.set()

        for signal_number in (signal.SIGTERM, signal.SIGINT):
            previous_handlers[signal_number] = signal.signal(signal_number, stop)
        try:
            while not self._stop.is_set():
                if self.run_once() is None:
                    self._stop.wait(self.poll_seconds)
        finally:
            for signal_number, handler in previous_handlers.items():
                signal.signal(signal_number, handler)

    def _dispatch(self, job: dict, *, now=None) -> dict:
        if job["kind"] == "poll_federal_register":
            return self._poll_federal_register(job, now=now)
        if job["kind"] == "ingest_pdf":
            return self._ingest_pdf(job)
        raise ValueError(f"Unsupported job kind: {job['kind']}")

    def _poll_federal_register(self, job: dict, *, now=None) -> dict:
        feed_id = job["payload"]["feed_id"]
        feed = self.queue.get_feed(feed_id)
        if feed is None:
            raise KeyError(f"Unknown feed: {feed_id}")
        try:
            batch = self.connector.discover(feed["configuration"])
            jobs = [
                {
                    "kind": "ingest_pdf",
                    "case_id": job["case_id"],
                    "source_id": job["source_id"],
                    "idempotency_key": f"federal-register:{job['source_id']}:{document['external_id']}",
                    "payload": document,
                    "priority": 50,
                    "max_attempts": 4,
                }
                for document in batch.documents
            ]
            enqueued = self.queue.enqueue_many(jobs, now=now)
        except Exception as error:
            self.queue.record_feed_poll(feed_id, error=str(error), now=now)
            raise
        self.queue.record_feed_poll(feed_id, now=now)
        return {
            "reported_documents": batch.reported_count,
            "discovered_documents": len(batch.documents),
            "enqueued_documents": enqueued,
            "request_urls": list(batch.request_urls),
        }

    def _ingest_pdf(self, job: dict) -> dict:
        payload = job["payload"]
        existing = self.repository.find_document_by_url(job["case_id"], payload["url"])
        if existing is not None:
            if existing["status"] == "processed":
                return {"outcome": "reused", "document_id": existing["id"]}
            self.extractor.extract_document(existing["id"])
            return {"outcome": "resumed", "document_id": existing["id"]}
        acquired = self.intake.ingest_url(
            case_id=job["case_id"],
            source_id=job["source_id"],
            url=payload["url"],
            title=payload["title"],
            source_date=date.fromisoformat(payload["source_date"]) if payload.get("source_date") else None,
            referrer=payload.get("referrer"),
        )
        self.extractor.extract_document(acquired.document_id)
        return {
            "outcome": "ingested",
            "document_id": acquired.document_id,
            "asset_sha256": acquired.asset_sha256,
        }


def build_worker(settings) -> Worker:
    database = Database(settings.database_url)
    repository = Repository(database, base_url=settings.base_url)
    worker_id = settings.worker_id or f"{socket.gethostname()}:{os.getpid()}"
    return Worker(
        queue=JobQueue(database),
        repository=repository,
        intake=IntakeService(repository, raw_dir=settings.raw_dir, max_download_bytes=settings.max_download_bytes),
        extractor=PdfExtractor(repository, raw_dir=settings.raw_dir),
        connector=FederalRegisterConnector(),
        worker_id=worker_id,
        lease_seconds=settings.job_lease_seconds,
        poll_seconds=settings.worker_poll_seconds,
    )
