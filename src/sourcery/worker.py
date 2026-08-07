import os
import signal
import socket
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Event

from sourcery.database import Database
from sourcery.extract import PdfExtractor
from sourcery.federal_register import FederalRegisterConnector
from sourcery.intake import IntakeService
from sourcery.jobs import JobQueue, LeaseLost
from sourcery.ocr import OcrEngineError, OcrProfile, OcrRunner
from sourcery.ocr_artifacts import OcrArtifactIntegrityError, OcrArtifactStore
from sourcery.repository import Repository
from sourcery.scout import CollectionScoutService
from sourcery.thread_watch import ThreadWatchService


SUPPORTED_JOB_KINDS = ("poll_federal_register", "scout_federal_register", "ingest_pdf", "ocr_page", "recheck_thread_watches")


class OcrAttemptFailure(RuntimeError):
    def __init__(self, warning_code: str, detail: str):
        super().__init__(detail)
        self.warning_code = warning_code


def _runner_failure_code(error: Exception) -> str:
    if isinstance(error, OcrEngineError):
        return error.code if error.code in {"ocr_timeout", "ocr_engine_error"} else "ocr_engine_error"
    return "ocr_engine_error"


def _artifact_failure_code(error: Exception) -> str:
    if isinstance(error, OcrArtifactIntegrityError):
        return "ocr_artifact_integrity"
    if isinstance(error, OSError):
        return "ocr_artifact_missing"
    return "ocr_engine_error"


def _ocr_terminal_failure_code(error: Exception) -> str:
    if isinstance(error, OcrAttemptFailure):
        return error.warning_code
    return "ocr_engine_error"


class Worker:
    def __init__(
        self,
        *,
        queue,
        repository,
        intake,
        extractor,
        connector,
        ocr_runner=None,
        ocr_artifact_store=None,
        thread_watches=None,
        scouts=None,
        raw_dir=None,
        worker_id: str,
        lease_seconds: int,
        poll_seconds: float = 2.0,
    ):
        self.queue = queue
        self.repository = repository
        self.intake = intake
        self.extractor = extractor
        self.connector = connector
        self.ocr_runner = ocr_runner
        self.ocr_artifact_store = ocr_artifact_store
        self.thread_watches = thread_watches
        self.scouts = scouts
        self.raw_dir = Path(raw_dir) if raw_dir is not None else None
        self.worker_id = worker_id
        self.lease_seconds = lease_seconds
        self.poll_seconds = poll_seconds
        self._stop = Event()

    def run_once(self, *, now=None) -> dict | None:
        now = now or datetime.now(timezone.utc)
        self.repository.recover_expired_terminal_ocr_jobs(now=now)
        self.queue.schedule_due_feeds(now=now)
        self.queue.schedule_due_scout_watches(now=now)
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
        except LeaseLost:
            raise
        except Exception as error:
            if job["kind"] == "ocr_page":
                return self.repository.fail_ocr_job(
                    job["id"],
                    worker_id=self.worker_id,
                    error=str(error),
                    warning_code=_ocr_terminal_failure_code(error),
                    now=now,
                )
            failed = self.queue.fail(job["id"], worker_id=self.worker_id, error=str(error), now=now)
            return failed
        if job["kind"] == "ocr_page":
            return result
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
        if job["kind"] == "scout_federal_register":
            return self._scout_federal_register(job, now=now)
        if job["kind"] == "ingest_pdf":
            return self._ingest_pdf(job)
        if job["kind"] == "ocr_page":
            return self._ocr_page(job)
        if job["kind"] == "recheck_thread_watches":
            return self._recheck_thread_watches(job)
        raise ValueError(f"Unsupported job kind: {job['kind']}")

    def _scout_federal_register(self, job: dict, *, now=None) -> dict:
        if self.scouts is None:
            raise RuntimeError("Collection Scout service is not configured")
        return self.scouts.run_federal_register_watch(job["payload"]["watch_id"], connector=self.connector, now=now)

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
                result = {"outcome": "reused", "document_id": existing["id"]}
                return self._enqueue_thread_watch_recheck(job, existing["id"], result)
            self.extractor.extract_document(existing["id"])
            result = {"outcome": "resumed", "document_id": existing["id"]}
            return self._enqueue_thread_watch_recheck(job, existing["id"], result)
        acquired = self.intake.ingest_url(
            case_id=job["case_id"],
            source_id=job["source_id"],
            url=payload["url"],
            title=payload["title"],
            source_date=date.fromisoformat(payload["source_date"]) if payload.get("source_date") else None,
            referrer=payload.get("referrer"),
        )
        self.extractor.extract_document(acquired.document_id)
        result = {
            "outcome": "ingested",
            "document_id": acquired.document_id,
            "asset_sha256": acquired.asset_sha256,
        }
        return self._enqueue_thread_watch_recheck(job, acquired.document_id, result)

    def _enqueue_thread_watch_recheck(self, job: dict, document_id: str, result: dict) -> dict:
        if self.thread_watches is not None and self.thread_watches.has_enabled_watches(job["case_id"]):
            follow_up = self.queue.enqueue(
                kind="recheck_thread_watches",
                case_id=job["case_id"],
                source_id=job["source_id"],
                idempotency_key=f"thread-watch:{job['case_id']}:{document_id}",
                payload={"document_id": document_id},
                priority=5,
                max_attempts=3,
            )
            result["thread_watch_job_id"] = follow_up["id"]
            result["thread_watch_job_created"] = follow_up["created"]
        return result

    def _recheck_thread_watches(self, job: dict) -> dict:
        if self.thread_watches is None:
            raise RuntimeError("Thread Watch service is not configured")
        return self.thread_watches.run_thread_watches_for_document(
            case_id=job["case_id"],
            document_id=job["payload"]["document_id"],
        )

    def _ocr_page(self, job: dict) -> dict:
        if self.ocr_runner is None or self.ocr_artifact_store is None or self.raw_dir is None:
            raise RuntimeError("OCR worker dependencies are not configured")
        payload = job["payload"]
        profile = self.ocr_runner.profile
        if payload["profile_hash"] != profile.profile_hash:
            raise ValueError("OCR job profile hash does not match the configured OCR profile")
        page = self.repository.get_page_ocr_input(payload["page_id"])
        if page is None:
            raise KeyError(f"Unknown page: {payload['page_id']}")
        raw_dir = self.raw_dir.resolve()
        raw_path = (raw_dir / page["storage_path"]).resolve()
        if not raw_path.is_relative_to(raw_dir):
            raise ValueError("OCR asset path escapes the raw directory")
        configuration = {"profile_hash": profile.profile_hash, **asdict(profile)}
        started_at = datetime.now(timezone.utc)
        try:
            result = self.ocr_runner.run(raw_path, page["page_number"])
        except Exception as error:
            code = _runner_failure_code(error)
            self.repository.record_ocr_attempt_failure(
                page["page_id"],
                tool="tesseract",
                version=getattr(self.ocr_runner, "engine_version", "unknown"),
                configuration=configuration,
                code=code,
                detail=str(error),
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
            )
            raise OcrAttemptFailure(code, str(error)) from error
        try:
            receipt = self.ocr_artifact_store.publish(
                page["asset_sha256"], page["page_number"], profile, result
            )
        except Exception as error:
            code = _artifact_failure_code(error)
            self.repository.record_ocr_attempt_failure(
                page["page_id"],
                tool="tesseract",
                version=getattr(self.ocr_runner, "engine_version", "unknown"),
                configuration=configuration,
                code=code,
                detail=str(error),
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
            )
            raise OcrAttemptFailure(code, str(error)) from error
        completed_at = datetime.now(timezone.utc)
        return self.repository.record_ocr_success(
            page["page_id"],
            job_id=job["id"],
            worker_id=self.worker_id,
            result=result,
            receipt=receipt,
            configuration=configuration,
            started_at=started_at,
            completed_at=completed_at,
        )


def build_worker(settings) -> Worker:
    database = Database(settings.database_url)
    repository = Repository(database, base_url=settings.base_url)
    queue = JobQueue(database)
    thread_watches = ThreadWatchService(database, repository)
    scouts = CollectionScoutService(database, repository)
    ocr_profile = OcrProfile(
        language=settings.ocr_language,
        timeout_seconds=settings.ocr_timeout_seconds,
        render_dpi=settings.ocr_render_dpi,
        min_confidence=settings.ocr_min_confidence,
    )
    worker_id = settings.worker_id or f"{socket.gethostname()}:{os.getpid()}"
    return Worker(
        queue=queue,
        repository=repository,
        intake=IntakeService(repository, raw_dir=settings.raw_dir, max_download_bytes=settings.max_download_bytes),
        extractor=PdfExtractor(repository, raw_dir=settings.raw_dir, queue=queue, ocr_profile=ocr_profile),
        connector=FederalRegisterConnector(),
        ocr_runner=OcrRunner(ocr_profile),
        ocr_artifact_store=OcrArtifactStore(settings.derived_dir),
        thread_watches=thread_watches,
        scouts=scouts,
        raw_dir=settings.raw_dir,
        worker_id=worker_id,
        lease_seconds=settings.job_lease_seconds,
        poll_seconds=settings.worker_poll_seconds,
    )
