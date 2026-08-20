from collections import Counter
from datetime import datetime, timedelta, timezone
import re

from sqlalchemy import delete, func, literal, select, text

from sourcery.ids import new_id
from sourcery.jobs import LeaseLost, _job_dict
from sourcery.models import Asset, Capture, Case, Document, Finding, Job, Page, Passage, ProcessingRun, Source
from sourcery.ocr import OcrResult
from sourcery.ocr_artifacts import ArtifactReceipt


class ExtractionIntegrityError(RuntimeError):
    pass


OCR_WARNING_CODES = {
    "suspect_embedded_text",
    "ocr_low_confidence",
    "ocr_no_machine_readable_text",
    "ocr_timeout",
    "ocr_engine_error",
    "ocr_artifact_missing",
    "ocr_artifact_integrity",
}

LIGHTBOX_CONFIGURATION_KEYS = (
    "profile_hash",
    "version",
    "language",
    "render_dpi",
    "timeout_seconds",
    "min_confidence",
    "min_words",
    "min_alphanumeric_characters",
    "normalizer_version",
    "extractor",
)
LIGHTBOX_METRIC_KEYS = ("confidence", "word_count", "alphanumeric_characters", "page_count")
LIGHTBOX_ARTIFACT_KEYS = ("relative_path", "text_sha256", "tsv_sha256", "receipt_sha256")


class ExtractionReceipt(dict):
    """Mapping receipt with the narrow pre-M2B integer Page alias."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return super().__getitem__("pages")[key]
        return super().__getitem__(key)


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _case_dict(case: Case) -> dict:
    return {
        "id": case.id,
        "slug": case.slug,
        "name": case.name,
        "purpose": case.purpose,
        "research_questions": case.research_questions,
        "source_policy": case.source_policy,
        "created_at": case.created_at.astimezone(timezone.utc).isoformat(),
    }


class Repository:
    def __init__(self, database, *, base_url="http://localhost:8777"):
        self.database = database
        self.base_url = base_url.rstrip("/")

    def create_case(self, *, name, purpose="", research_questions=None, source_policy=None):
        purpose = "" if purpose is None else purpose
        research_questions = list(research_questions or [])
        source_policy = dict(source_policy or {})
        with self.database.session() as session:
            slug = _slugify(name)
            existing = session.scalar(select(Case).where(Case.slug == slug).with_for_update())
            if existing:
                # Existing callers remain slug-idempotent. Only an exact-name
                # request may fill metadata left at the title-only defaults;
                # established policy is never overwritten or merged here.
                if existing.name == name:
                    if existing.purpose == "" and purpose:
                        existing.purpose = purpose
                    if existing.research_questions == [] and research_questions:
                        existing.research_questions = research_questions
                    if existing.source_policy == {} and source_policy:
                        existing.source_policy = source_policy
                    session.flush()
                return _case_dict(existing)
            case = Case(
                id=new_id("case"),
                slug=slug,
                name=name,
                purpose=purpose,
                research_questions=research_questions,
                source_policy=source_policy,
            )
            session.add(case)
            session.flush()
            return _case_dict(case)

    def get_case(self, case_id: str):
        with self.database.session() as session:
            case = session.get(Case, case_id)
            return _case_dict(case) if case else None

    def list_cases(self, *, limit=50):
        with self.database.session() as session:
            cases = session.scalars(select(Case).order_by(Case.created_at.desc()).limit(min(max(limit, 1), 50))).all()
            return [_case_dict(case) for case in cases]

    def create_source(self, *, case_id, name, publisher, source_page_url, source_type="official_repository"):
        with self.database.session() as session:
            existing = session.scalar(
                select(Source).where(Source.case_id == case_id, Source.source_page_url == source_page_url)
            )
            if existing:
                return {
                    "id": existing.id,
                    "case_id": existing.case_id,
                    "name": existing.name,
                    "publisher": existing.publisher,
                    "source_type": existing.source_type,
                    "source_page_url": existing.source_page_url,
                }
            source = Source(
                id=new_id("src"),
                case_id=case_id,
                name=name,
                publisher=publisher,
                source_type=source_type,
                source_page_url=source_page_url,
            )
            session.add(source)
            session.flush()
            return {
                "id": source.id,
                "case_id": source.case_id,
                "name": source.name,
                "publisher": source.publisher,
                "source_type": source.source_type,
                "source_page_url": source.source_page_url,
            }

    def find_document_by_url(self, case_id: str, url: str):
        with self.database.session() as session:
            document = session.scalar(
                select(Document)
                .join(Capture, Capture.id == Document.capture_id)
                .where(Document.case_id == case_id, Capture.url == url, Capture.outcome == "succeeded")
                .order_by(Document.created_at.desc())
            )
            if document is None:
                return None
            return {
                "id": document.id,
                "title": document.title,
                "status": document.status,
                "asset_sha256": document.asset_sha256,
            }

    def start_capture(self, *, case_id, source_id, url, referrer, collector):
        with self.database.session() as session:
            capture = Capture(
                id=new_id("cap"),
                case_id=case_id,
                source_id=source_id,
                url=url,
                referrer=referrer,
                collector=collector,
            )
            session.add(capture)
            session.flush()
            return capture.id

    def fail_capture(self, capture_id, *, error, http_status=None, response_metadata=None):
        with self.database.session() as session:
            capture = session.get(Capture, capture_id)
            capture.outcome = "failed"
            capture.error = error
            capture.http_status = http_status
            capture.response_metadata = response_metadata or {}
            capture.completed_at = datetime.now(timezone.utc)

    def complete_capture_with_document(
        self,
        *,
        case_id,
        source_id,
        capture_id,
        sha256,
        byte_size,
        media_type,
        storage_path,
        title,
        source_date=None,
        http_status,
        response_metadata,
    ):
        with self.database.session() as session:
            asset = session.get(Asset, sha256)
            deduplicated = asset is not None
            if asset is None:
                asset = Asset(
                    sha256=sha256,
                    byte_size=byte_size,
                    media_type=media_type,
                    storage_path=storage_path,
                )
                session.add(asset)
            capture = session.get(Capture, capture_id)
            capture.outcome = "succeeded"
            capture.http_status = http_status
            capture.response_metadata = response_metadata
            capture.completed_at = datetime.now(timezone.utc)
            document = Document(
                id=new_id("doc"),
                case_id=case_id,
                source_id=source_id,
                capture_id=capture_id,
                asset_sha256=sha256,
                title=title,
                source_date=source_date,
            )
            session.add(document)
            session.flush()
            return document.id, deduplicated

    def inspect_provenance(self, document_id: str):
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                return None
            capture = session.get(Capture, document.capture_id)
            asset = session.get(Asset, document.asset_sha256)
            source = session.get(Source, document.source_id) if document.source_id else None
            return {
                "document_id": document.id,
                "capture": {
                    "id": capture.id,
                    "url": capture.url,
                    "referrer": capture.referrer,
                    "requested_at": capture.requested_at.astimezone(timezone.utc).isoformat(),
                    "completed_at": capture.completed_at.astimezone(timezone.utc).isoformat(),
                    "http_status": capture.http_status,
                    "response_metadata": capture.response_metadata,
                    "collector": capture.collector,
                    "outcome": capture.outcome,
                },
                "asset": {
                    "sha256": asset.sha256,
                    "byte_size": asset.byte_size,
                    "media_type": asset.media_type,
                    "storage_path": asset.storage_path,
                },
                "source": {
                    "id": source.id,
                    "name": source.name,
                    "publisher": source.publisher,
                    "source_type": source.source_type,
                    "source_page_url": source.source_page_url,
                } if source else None,
            }

    def capture_outcomes(self, case_id: str):
        with self.database.session() as session:
            outcomes = session.scalars(select(Capture.outcome).where(Capture.case_id == case_id)).all()
            return dict(Counter(outcomes))

    def get_document_asset(self, document_id: str):
        with self.database.session() as session:
            row = session.execute(
                select(Document, Asset)
                .join(Asset, Asset.sha256 == Document.asset_sha256)
                .where(Document.id == document_id)
            ).one_or_none()
            if row is None:
                return None
            document, asset = row
            return {
                "document_id": document.id,
                "case_id": document.case_id,
                "source_id": document.source_id,
                "storage_path": asset.storage_path,
                "sha256": asset.sha256,
            }

    def get_page_ocr_input(self, page_id: str) -> dict | None:
        with self.database.session() as session:
            row = session.execute(
                select(Page, Document, Asset)
                .join(Document, Document.id == Page.document_id)
                .join(Asset, Asset.sha256 == Document.asset_sha256)
                .where(Page.id == page_id)
            ).one_or_none()
            if row is None:
                return None
            page, document, asset = row
            return {
                "page_id": page.id,
                "document_id": document.id,
                "case_id": document.case_id,
                "source_id": document.source_id,
                "page_number": page.page_number,
                "asset_sha256": asset.sha256,
                "storage_path": asset.storage_path,
            }

    def record_ocr_success(
        self,
        page_id: str,
        *,
        job_id: str,
        worker_id: str,
        result: OcrResult,
        receipt: ArtifactReceipt,
        configuration: dict,
        started_at: datetime,
        completed_at: datetime,
    ) -> dict:
        with self.database.session() as session:
            job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
            if job is None:
                raise KeyError(f"Unknown job: {job_id}")
            if job.kind != "ocr_page":
                raise ValueError(f"Job {job_id} is not an OCR page job")
            if job.state != "leased" or job.lease_owner != worker_id:
                raise LeaseLost(f"{worker_id} does not own the active lease for {job_id}")
            if job.payload.get("page_id") != page_id:
                raise ValueError(f"OCR job {job_id} does not belong to page {page_id}")
            row = session.execute(
                select(Page, Document)
                .join(Document, Document.id == Page.document_id)
                .where(Page.id == page_id)
                .with_for_update(of=Page)
            ).one_or_none()
            if row is None:
                raise KeyError(f"Unknown page: {page_id}")
            page, document = row
            if result.status == "ocr_searchable":
                page.text = result.text
                page.search_text_source = "ocr"
            else:
                page.text = ""
                page.search_text_source = "none"
            page.ocr_text = result.text
            page.quality_status = result.status
            page.ocr_confidence = result.confidence
            page.ocr_artifact_path = receipt.relative_path
            page.char_count = len(page.text)
            page.updated_at = completed_at
            session.execute(delete(Passage).where(Passage.page_id == page.id))
            if page.text.strip():
                session.add(
                    Passage(
                        id=new_id("passage"),
                        page_id=page.id,
                        document_id=document.id,
                        case_id=document.case_id,
                        ordinal=1,
                        text=page.text,
                    )
                )
            session.add(
                ProcessingRun(
                    id=new_id("run"),
                    document_id=document.id,
                    page_id=page.id,
                    tool=result.engine,
                    version=result.engine_version,
                    configuration=configuration,
                    metrics={
                        "confidence": result.confidence,
                        "word_count": result.word_count,
                        "alphanumeric_characters": result.alphanumeric_characters,
                    },
                    artifacts={
                        "relative_path": receipt.relative_path,
                        "text_sha256": receipt.text_sha256,
                        "tsv_sha256": receipt.tsv_sha256,
                        "receipt_sha256": receipt.receipt_sha256,
                    },
                    outcome="succeeded",
                    warnings=list(result.warnings),
                    started_at=started_at,
                    completed_at=completed_at,
                )
            )
            result_payload = {
                "outcome": "ocr_processed",
                "page_id": page.id,
                "quality_status": page.quality_status,
                "ocr_artifact_path": page.ocr_artifact_path,
            }
            job.state = "succeeded"
            job.result = result_payload
            job.last_error = None
            job.lease_owner = None
            job.leased_at = None
            job.leased_until = None
            job.completed_at = completed_at
            job.updated_at = completed_at
            session.flush()
            return _job_dict(job)

    def record_ocr_attempt_failure(
        self,
        page_id: str,
        *,
        tool: str,
        version: str,
        configuration: dict,
        code: str,
        detail: str,
        started_at: datetime,
        completed_at: datetime,
    ) -> None:
        with self.database.session() as session:
            page = session.scalar(select(Page).where(Page.id == page_id).with_for_update())
            if page is None:
                raise KeyError(f"Unknown page: {page_id}")
            session.add(
                ProcessingRun(
                    id=new_id("run"),
                    document_id=page.document_id,
                    page_id=page.id,
                    tool=tool,
                    version=version,
                    configuration=configuration,
                    metrics={},
                    artifacts={},
                    outcome="failed",
                    warnings=[code, detail],
                    started_at=started_at,
                    completed_at=completed_at,
                )
            )

    def fail_ocr_job(
        self,
        job_id: str,
        *,
        worker_id: str,
        error: str,
        warning_code: str,
        now: datetime,
    ) -> dict:
        with self.database.session() as session:
            job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
            if job is None:
                raise KeyError(f"Unknown job: {job_id}")
            if job.kind != "ocr_page":
                raise ValueError(f"Job {job_id} is not an OCR page job")
            if job.state != "leased" or job.lease_owner != worker_id:
                raise LeaseLost(f"{worker_id} does not own the active lease for {job_id}")
            job.last_error = error[:8000]
            job.lease_owner = None
            job.leased_at = None
            job.leased_until = None
            if job.attempts >= job.max_attempts:
                page = session.scalar(
                    select(Page).where(Page.id == job.payload["page_id"]).with_for_update()
                )
                if page is None:
                    raise KeyError(f"Unknown page: {job.payload['page_id']}")
                job.state = "failed"
                job.completed_at = now
                self._mark_ocr_terminal_failure(session, page, warning_code=warning_code, now=now)
            else:
                backoff_seconds = min(60 * (2 ** (job.attempts - 1)), 3600)
                job.state = "queued"
                job.available_at = now + timedelta(seconds=backoff_seconds)
                job.completed_at = None
            job.updated_at = now
            session.flush()
            return _job_dict(job)

    def mark_ocr_terminal_failure(self, page_id: str, *, warning_code: str) -> None:
        with self.database.session() as session:
            page = session.scalar(select(Page).where(Page.id == page_id).with_for_update())
            if page is None:
                raise KeyError(f"Unknown page: {page_id}")
            self._mark_ocr_terminal_failure(session, page, warning_code=warning_code)

    def recover_expired_terminal_ocr_jobs(self, *, now: datetime) -> int:
        recovered = 0
        with self.database.session() as session:
            jobs = session.scalars(
                select(Job)
                .where(
                    Job.kind == "ocr_page",
                    Job.state == "leased",
                    Job.leased_until < now,
                    Job.attempts >= Job.max_attempts,
                )
                .with_for_update(skip_locked=True)
            ).all()
            for job in jobs:
                page_id = job.payload["page_id"]
                page = session.scalar(select(Page).where(Page.id == page_id).with_for_update())
                if page is None:
                    raise KeyError(f"Unknown page: {page_id}")
                job.state = "failed"
                job.last_error = "Job lease expired after the final allowed attempt"
                job.lease_owner = None
                job.leased_at = None
                job.leased_until = None
                job.completed_at = now
                job.updated_at = now
                prior_warning = session.scalar(
                    select(ProcessingRun.warnings)
                    .where(ProcessingRun.page_id == page.id, ProcessingRun.outcome == "failed")
                    .order_by(ProcessingRun.completed_at.desc(), ProcessingRun.started_at.desc())
                    .limit(1)
                )
                warning_code = (
                    prior_warning[0]
                    if prior_warning and prior_warning[0] in OCR_WARNING_CODES
                    else "ocr_engine_error"
                )
                self._mark_ocr_terminal_failure(session, page, warning_code=warning_code, now=now)
                recovered += 1
        return recovered

    @staticmethod
    def _mark_ocr_terminal_failure(session, page: Page, *, warning_code: str, now=None) -> None:
        if warning_code not in OCR_WARNING_CODES:
            raise ValueError(f"Unsupported OCR warning code: {warning_code}")
        if page.quality_status == "ocr_pending":
            page.quality_status = "ocr_failed"
            page.quality_signals = {**page.quality_signals, "ocr_terminal_warning": warning_code}
            page.updated_at = now or datetime.now(timezone.utc)

    def get_asset(self, sha256: str):
        with self.database.session() as session:
            asset = session.get(Asset, sha256)
            if asset is None:
                return None
            return {
                "sha256": asset.sha256,
                "byte_size": asset.byte_size,
                "media_type": asset.media_type,
                "storage_path": asset.storage_path,
            }

    def store_extraction(self, document_id: str, *, pages, tool, version, configuration, warnings):
        pages = list(pages)
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(f"Unknown document: {document_id}")
            observed_count = len(pages)
            existing_pages = {
                page.page_number: page
                for page in session.scalars(
                    select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
                ).all()
            }
            if document.page_count is not None and document.page_count != observed_count:
                raise ExtractionIntegrityError(
                    f"Document {document_id} stored page count {document.page_count} "
                    f"differs from observed count {observed_count}"
                )
            if existing_pages and len(existing_pages) != observed_count:
                raise ExtractionIntegrityError(
                    f"Document {document_id} stored Page count {len(existing_pages)} "
                    f"differs from observed count {observed_count}"
                )
            page_numbers = [item["page_number"] for item in pages]
            if page_numbers != list(range(1, observed_count + 1)):
                raise ExtractionIntegrityError(
                    f"Document {document_id} extraction pages are not contiguous from 1"
                )
            unexpected_numbers = set(existing_pages) - set(page_numbers)
            if unexpected_numbers:
                raise ExtractionIntegrityError(
                    f"Document {document_id} has existing Pages outside the observed page count"
                )
            page_records = []
            for extracted in pages:
                native_text = extracted.get("native_text", extracted.get("text", ""))
                classified_status = extracted.get("quality_status") or (
                    "native_searchable" if native_text.strip() else "unclassified"
                )
                page = existing_pages.get(extracted["page_number"])
                if page is None:
                    page = Page(
                        id=new_id("page"),
                        document_id=document_id,
                        page_number=extracted["page_number"],
                        source_label=extracted["source_label"],
                        text="",
                        native_text="",
                        search_text_source="none",
                        quality_status="unclassified",
                        char_count=0,
                    )
                    session.add(page)
                previous_status = page.quality_status
                page.source_label = extracted["source_label"]
                page.native_text = native_text
                page.quality_signals = extracted.get("quality_signals", {})
                page.updated_at = datetime.now(timezone.utc)

                if previous_status == "ocr_searchable":
                    selected_status = "ocr_searchable"
                elif previous_status == "ocr_quarantined" and classified_status == "ocr_pending":
                    requested_profile = extracted.get("requested_ocr_profile_hash")
                    previous_profile = self._latest_ocr_profile_hash(session, page.id)
                    selected_status = (
                        "ocr_pending"
                        if previous_profile and requested_profile != previous_profile
                        else "ocr_quarantined"
                    )
                else:
                    selected_status = classified_status

                page.quality_status = selected_status
                if selected_status == "ocr_searchable":
                    page.text = page.ocr_text or ""
                    page.search_text_source = "ocr"
                elif selected_status == "native_searchable":
                    page.text = native_text
                    page.search_text_source = "native"
                else:
                    page.text = ""
                    page.search_text_source = "none"
                page.char_count = len(page.text)
                session.flush()
                session.execute(delete(Passage).where(Passage.page_id == page.id))
                if page.text.strip():
                    session.add(
                        Passage(
                            id=new_id("passage"),
                            page_id=page.id,
                            document_id=document_id,
                            case_id=document.case_id,
                            ordinal=1,
                            text=page.text,
                        )
                    )
                page_records.append({
                    "id": page.id,
                    "case_id": document.case_id,
                    "page_number": page.page_number,
                    "quality_status": page.quality_status,
                })
            run = ProcessingRun(
                id=new_id("run"),
                document_id=document_id,
                tool=tool,
                version=version,
                configuration=configuration,
                outcome="succeeded",
                warnings=warnings,
                completed_at=datetime.now(timezone.utc),
            )
            session.add(run)
            document.status = "processed"
            document.page_count = observed_count
            return ExtractionReceipt({
                "pages": page_records,
                "ocr_candidate_page_ids": [
                    page["id"] for page in page_records if page["quality_status"] == "ocr_pending"
                ],
            })

    @staticmethod
    def _latest_ocr_profile_hash(session, page_id: str) -> str | None:
        runs = session.scalars(
            select(ProcessingRun)
            .where(ProcessingRun.page_id == page_id, ProcessingRun.outcome == "succeeded")
            .order_by(ProcessingRun.completed_at.desc(), ProcessingRun.started_at.desc())
        ).all()
        for run in runs:
            profile_hash = run.configuration.get("profile_hash")
            if profile_hash:
                return str(profile_hash)
        return None

    def get_case_reclassification_inputs(self, case_id: str, *, max_pages: int = 10_000) -> list[dict]:
        with self.database.session() as session:
            rows = session.execute(
                select(Document, Asset, Page)
                .join(Asset, Asset.sha256 == Document.asset_sha256)
                .join(Page, Page.document_id == Document.id)
                .where(Document.case_id == case_id)
                .order_by(Document.id, Page.page_number)
                .limit(max_pages + 1)
            ).all()
            if len(rows) > max_pages:
                raise ExtractionIntegrityError(
                    f"Case {case_id} exceeds the {max_pages}-Page reclassification bound"
                )
            documents: dict[str, dict] = {}
            for document, asset, page in rows:
                item = documents.setdefault(document.id, {
                    "document_id": document.id,
                    "case_id": document.case_id,
                    "source_id": document.source_id,
                    "storage_path": asset.storage_path,
                    "page_count": document.page_count,
                    "pages": [],
                })
                item["pages"].append({
                    "id": page.id,
                    "page_number": page.page_number,
                    "source_label": page.source_label,
                    "native_text": page.native_text,
                    "quality_status": page.quality_status,
                    "ocr_profile_hash": self._latest_ocr_profile_hash(session, page.id),
                })
            return list(documents.values())

    def record_processing_failure(self, document_id: str, *, tool, version, error):
        with self.database.session() as session:
            document = session.get(Document, document_id)
            document.status = "processing_failed"
            session.add(
                ProcessingRun(
                    id=new_id("run"),
                    document_id=document_id,
                    tool=tool,
                    version=version,
                    configuration={},
                    outcome="failed",
                    warnings=[error],
                    completed_at=datetime.now(timezone.utc),
                )
            )

    def get_document(self, document_id: str):
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                return None
            pages = session.scalars(
                select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
            ).all()
            runs = session.scalars(
                select(ProcessingRun)
                .where(ProcessingRun.document_id == document_id)
                .order_by(ProcessingRun.started_at.desc())
            ).all()
            return {
                "id": document.id,
                "case_id": document.case_id,
                "title": document.title,
                "source_date": document.source_date.isoformat() if document.source_date else None,
                "status": document.status,
                "page_count": document.page_count,
                "asset_sha256": document.asset_sha256,
                "pages": [
                    {
                        "id": page.id,
                        "page_number": page.page_number,
                        "source_label": page.source_label,
                        "quality_status": page.quality_status,
                        "extraction_status": page.quality_status,
                        "char_count": page.char_count,
                    }
                    for page in pages
                ],
                "processing": [
                    {
                        "id": run.id,
                        "tool": run.tool,
                        "version": run.version,
                        "configuration": run.configuration,
                        "outcome": run.outcome,
                        "warnings": run.warnings,
                    }
                    for run in runs
                ],
            }

    def get_document_verification_projection(self, document_id: str, *, max_pages: int = 7):
        max_pages = max(1, min(max_pages, 100))
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                return None
            pages = session.scalars(
                select(Page)
                .where(Page.document_id == document_id)
                .order_by(Page.page_number)
                .limit(max_pages + 1)
            ).all()
            return {
                "id": document.id,
                "case_id": document.case_id,
                "title": document.title,
                "source_date": document.source_date.isoformat() if document.source_date else None,
                "status": document.status,
                "page_count": document.page_count,
                "asset_sha256": document.asset_sha256,
                "pages": [
                    {
                        "id": page.id,
                        "page_number": page.page_number,
                        "quality_status": page.quality_status,
                    }
                    for page in pages[:max_pages]
                ],
                "pages_truncated": len(pages) > max_pages,
            }

    def get_page(self, page_id: str):
        with self.database.session() as session:
            row = session.execute(
                select(Page, Document, Asset, Capture)
                .join(Document, Document.id == Page.document_id)
                .join(Asset, Asset.sha256 == Document.asset_sha256)
                .join(Capture, Capture.id == Document.capture_id)
                .where(Page.id == page_id)
            ).one_or_none()
            if row is None:
                return None
            page, document, asset, capture = row
            neighbors = session.execute(
                select(Page.id, Page.page_number)
                .where(
                    Page.document_id == document.id,
                    Page.page_number.in_([page.page_number - 1, page.page_number + 1]),
                )
            ).all()
            current_run = self._current_lightbox_run(session, page)
            selected_run = self._selected_lightbox_run(session, page, current_run=current_run)
            neighbor_map = {number: neighbor_id for neighbor_id, number in neighbors}
            return {
                "id": page.id,
                "case_id": document.case_id,
                "document_id": document.id,
                "document_title": document.title,
                "page_number": page.page_number,
                "source_label": page.source_label,
                "text": page.text,
                "native_text": page.native_text,
                "ocr_text": page.ocr_text,
                "search_text_source": page.search_text_source,
                "quality_status": page.quality_status,
                "extraction_status": page.quality_status,
                "ocr_confidence": float(page.ocr_confidence) if page.ocr_confidence is not None else None,
                "quality_signals": page.quality_signals,
                "ocr_artifact_path": page.ocr_artifact_path,
                "warning_codes": self._page_warning_codes(session, page, current_run=current_run),
                "previous_page_id": neighbor_map.get(page.page_number - 1),
                "next_page_id": neighbor_map.get(page.page_number + 1),
                "asset_sha256": asset.sha256,
                "asset_url": f"{self.base_url}/assets/{asset.sha256}",
                "lightbox_url": f"{self.base_url}/lightbox/pages/{page.id}",
                "source_url": capture.url,
                "acquired_at": capture.completed_at.astimezone(timezone.utc).isoformat(),
                "processing": [self._lightbox_processing_receipt(selected_run)] if selected_run else [],
                "current_processing": [self._lightbox_processing_receipt(current_run)]
                if current_run and (selected_run is None or current_run.id != selected_run.id)
                else [],
            }

    def search(self, *, case_id: str, query: str, limit: int = 20):
        limit = max(1, min(limit, 50))
        normalized_query = " ".join(query.split())
        tsquery = func.websearch_to_tsquery("english", normalized_query)
        rank = func.ts_rank_cd(Passage.search_vector, tsquery)
        search_statuses = ("native_searchable", "ocr_searchable")
        with self.database.session() as session:
            rows = session.execute(
                select(Passage, Page, Document, rank.label("rank"))
                .join(Page, Page.id == Passage.page_id)
                .join(Document, Document.id == Passage.document_id)
                .where(
                    Passage.case_id == case_id,
                    Page.quality_status.in_(search_statuses),
                    Passage.search_vector.op("@@")(tsquery),
                )
                .order_by(rank.desc(), Document.title, Page.page_number)
                .limit(limit)
            ).all()
            source_rows = [
                self._passage_result(
                    session, passage, page, document, float(score), "PostgreSQL English full-text search"
                )
                for passage, page, document, score in rows
            ]
            finding_rank = func.ts_rank_cd(Finding.search_vector, tsquery)
            finding_rows = session.execute(
                select(Finding, finding_rank.label("rank"))
                .where(Finding.case_id == case_id, Finding.search_vector.op("@@")(tsquery))
                .order_by(finding_rank.desc(), Finding.updated_at.desc())
                .limit(limit)
            ).all()
            finding_results = [
                {
                    "result_type": "finding",
                    "finding_id": finding.id,
                    "title": finding.title,
                    "question": finding.question,
                    "status": finding.status,
                    "text": finding.current_assessment[:1200],
                    "path": finding.path,
                    "score": float(score),
                    "match_reason": "PostgreSQL English full-text search over prior Finding",
                }
                for finding, score in finding_rows
            ]
            exact_results = sorted(
                [*source_rows, *finding_results],
                key=lambda result: (
                    -result["score"],
                    result["result_type"],
                    result.get("passage_id", result.get("finding_id", "")),
                ),
            )[:limit]
            if len(exact_results) >= limit or len(normalized_query) < 4:
                return exact_results

            session.execute(text("SET LOCAL pg_trgm.word_similarity_threshold = 0.30"))
            similarity = func.word_similarity(normalized_query, Passage.text)
            fallback = select(Passage, Page, Document, similarity.label("similarity")) \
                .join(Page, Page.id == Passage.page_id) \
                .join(Document, Document.id == Passage.document_id) \
                .where(
                    Passage.case_id == case_id,
                    Page.quality_status.in_(search_statuses),
                    literal(normalized_query).op("<%")(Passage.text),
                )
            passage_ids = [row[0].id for row in rows]
            if passage_ids:
                fallback = fallback.where(Passage.id.not_in(passage_ids))
            fallback_rows = session.execute(
                fallback.order_by(similarity.desc(), Document.title, Page.page_number)
                .limit(limit - len(exact_results))
            ).all()
            # word_similarity scores are useful only within the fallback set; keep
            # them after globally ranked exact FTS results rather than comparing them.
            return exact_results + [
                self._passage_result(
                    session,
                    passage,
                    page,
                    document,
                    float(score),
                    "PostgreSQL trigram word similarity fallback",
                )
                for passage, page, document, score in fallback_rows
            ]

    def search_exact(self, *, case_id: str, phrase: str, limit: int = 20):
        limit = max(1, min(limit, 50))
        with self.database.session() as session:
            rows = session.execute(
                select(Passage, Page, Document)
                .join(Page, Page.id == Passage.page_id)
                .join(Document, Document.id == Passage.document_id)
                .where(
                    Passage.case_id == case_id,
                    Page.quality_status.in_(("native_searchable", "ocr_searchable")),
                    func.strpos(func.lower(Passage.text), phrase.lower()) > 0,
                )
                .order_by(Document.title, Page.page_number)
                .limit(limit)
            ).all()
            return [
                self._passage_result(session, passage, page, document, 1.0, "case-insensitive exact phrase")
                for passage, page, document in rows
            ]

    def search_document(self, *, case_id: str, document_id: str, query: str, limit: int = 20):
        """Run bounded FTS inside one known Case Document for Thread Watch receipts."""
        bounded_limit = max(1, min(limit, 20))
        normalized_query = " ".join(query.split())
        tsquery = func.websearch_to_tsquery("english", normalized_query)
        rank = func.ts_rank_cd(Passage.search_vector, tsquery)
        with self.database.session() as session:
            rows = session.execute(
                select(Passage, Page, Document, rank.label("rank"))
                .join(Page, Page.id == Passage.page_id)
                .join(Document, Document.id == Passage.document_id)
                .where(
                    Passage.case_id == case_id,
                    Passage.document_id == document_id,
                    Document.case_id == case_id,
                    Page.quality_status.in_(("native_searchable", "ocr_searchable")),
                    Passage.search_vector.op("@@")(tsquery),
                )
                .order_by(rank.desc(), Page.page_number, Passage.ordinal)
                .limit(bounded_limit)
            ).all()
            return [
                self._passage_result(
                    session,
                    passage,
                    page,
                    document,
                    float(score),
                    "PostgreSQL English full-text search scoped to triggering Document",
                )
                for passage, page, document, score in rows
            ]

    @staticmethod
    def _safe_lightbox_mapping(values: dict, keys: tuple[str, ...]) -> dict:
        return {
            key: values[key]
            for key in keys
            if key in values and isinstance(values[key], (str, int, float, bool))
        }

    @staticmethod
    def _latest_run_order():
        return (ProcessingRun.completed_at.desc().nullslast(), ProcessingRun.started_at.desc(), ProcessingRun.id.desc())

    def _current_lightbox_run(self, session, page: Page) -> ProcessingRun | None:
        page_run = session.scalar(
            select(ProcessingRun)
            .where(ProcessingRun.page_id == page.id)
            .order_by(*self._latest_run_order())
            .limit(1)
        )
        if page_run is not None:
            return page_run
        return session.scalar(
            select(ProcessingRun)
            .where(
                ProcessingRun.document_id == page.document_id,
                ProcessingRun.page_id.is_(None),
                ProcessingRun.tool == "pypdf",
                ProcessingRun.outcome == "succeeded",
            )
            .order_by(*self._latest_run_order())
            .limit(1)
        )

    def _selected_lightbox_run(self, session, page: Page, *, current_run: ProcessingRun | None) -> ProcessingRun | None:
        if not page.ocr_artifact_path:
            return current_run
        succeeded_runs = session.scalars(
            select(ProcessingRun)
            .where(ProcessingRun.page_id == page.id, ProcessingRun.outcome == "succeeded")
            .order_by(*self._latest_run_order())
        ).all()
        for run in succeeded_runs:
            if (run.artifacts or {}).get("relative_path") == page.ocr_artifact_path:
                return run
        return current_run

    def _lightbox_processing_receipt(self, run: ProcessingRun) -> dict:
        return {
            "tool": run.tool,
            "version": run.version,
            "outcome": run.outcome,
            "warnings": [code for code in run.warnings if code in OCR_WARNING_CODES],
            "configuration": self._safe_lightbox_mapping(run.configuration or {}, LIGHTBOX_CONFIGURATION_KEYS),
            "metrics": self._safe_lightbox_mapping(run.metrics or {}, LIGHTBOX_METRIC_KEYS),
            "artifacts": self._safe_lightbox_mapping(run.artifacts or {}, LIGHTBOX_ARTIFACT_KEYS),
        }

    def _page_warning_codes(self, session, page: Page, *, current_run: ProcessingRun | None = None) -> list[str]:
        run = current_run or session.scalar(
            select(ProcessingRun)
            .where(ProcessingRun.page_id == page.id)
            .order_by(*self._latest_run_order())
            .limit(1)
        )
        warnings = run.warnings if run and run.page_id == page.id else []
        terminal_warning = (page.quality_signals or {}).get("ocr_terminal_warning")
        if terminal_warning:
            warnings = [*warnings, terminal_warning]
        return list(dict.fromkeys(code for code in warnings if code in OCR_WARNING_CODES))

    def _passage_result(self, session, passage, page, document, score, match_reason):
        text = passage.text.strip()
        return {
            "result_type": "source_passage",
            "passage_id": passage.id,
            "page_id": page.id,
            "document_id": document.id,
            "document_title": document.title,
            "page_number": page.page_number,
            "source_label": page.source_label,
            "text": text[:1200],
            "score": score,
            "match_reason": match_reason,
            "text_source": page.search_text_source,
            "ocr_confidence": float(page.ocr_confidence) if page.ocr_confidence is not None else None,
            "quality_status": page.quality_status,
            "warning_codes": self._page_warning_codes(session, page),
            "lightbox_url": f"{self.base_url}/lightbox/pages/{page.id}",
        }

    def get_passage_context(self, passage_id: str):
        with self.database.session() as session:
            passage = session.get(Passage, passage_id)
            return self.get_page(passage.page_id) if passage else None

    def get_case_coverage(self, case_id: str):
        with self.database.session() as session:
            known_documents = session.scalar(select(func.count()).select_from(Document).where(Document.case_id == case_id))
            processed_documents = session.scalar(
                select(func.count()).select_from(Document).where(Document.case_id == case_id, Document.status == "processed")
            )
            known_pages = session.scalar(
                select(func.count()).select_from(Page).join(Document).where(Document.case_id == case_id)
            )
            status_counts = dict(
                session.execute(
                    select(Page.quality_status, func.count())
                    .join(Document)
                    .where(Document.case_id == case_id)
                    .group_by(Page.quality_status)
                ).all()
            )
            categories = {
                "unclassified_pages": status_counts.get("unclassified", 0),
                "native_searchable_pages": status_counts.get("native_searchable", 0),
                "ocr_searchable_pages": status_counts.get("ocr_searchable", 0),
                "pending_ocr_pages": status_counts.get("ocr_pending", 0),
                "quarantined_ocr_pages": status_counts.get("ocr_quarantined", 0),
                "failed_ocr_pages": status_counts.get("ocr_failed", 0),
                "blank_pages": status_counts.get("blank", 0),
            }
            searchable_pages = categories["native_searchable_pages"] + categories["ocr_searchable_pages"]
            failed_captures = session.scalar(
                select(func.count()).select_from(Capture).where(Capture.case_id == case_id, Capture.outcome == "failed")
            )
            quarantined = session.scalar(
                select(func.count()).select_from(Document).where(Document.case_id == case_id, Document.status == "quarantined")
            )
            return {
                "known_documents": known_documents,
                "acquired_documents": known_documents,
                "processed_documents": processed_documents,
                "known_pages": known_pages,
                "searchable_pages": searchable_pages,
                "unsearchable_pages": known_pages - searchable_pages,
                "failed_captures": failed_captures,
                "quarantined_documents": quarantined,
                "searchable_percent": round((searchable_pages / known_pages * 100), 1) if known_pages else 0.0,
                **categories,
            }

    def list_case_assets(self, case_id: str):
        with self.database.session() as session:
            assets = session.scalars(
                select(Asset)
                .join(Document, Document.asset_sha256 == Asset.sha256)
                .where(Document.case_id == case_id)
                .distinct()
                .order_by(Asset.storage_path)
            ).all()
            return [
                {
                    "sha256": asset.sha256,
                    "byte_size": asset.byte_size,
                    "media_type": asset.media_type,
                    "storage_path": asset.storage_path,
                }
                for asset in assets
            ]

    def corpus_stats(self):
        with self.database.session() as session:
            return {
                "cases": session.scalar(select(func.count()).select_from(Case)),
                "documents": session.scalar(select(func.count()).select_from(Document)),
                "assets": session.scalar(select(func.count()).select_from(Asset)),
                "pages": session.scalar(select(func.count()).select_from(Page)),
                "searchable_pages": session.scalar(select(func.count()).select_from(Page).where(Page.char_count > 0)),
            }

    def citations_belong_to_case(self, case_id: str, page_ids: list[str]):
        if not page_ids:
            return True
        with self.database.session() as session:
            count = session.scalar(
                select(func.count())
                .select_from(Page)
                .join(Document)
                .where(Document.case_id == case_id, Page.id.in_(page_ids))
            )
            return count == len(set(page_ids))

    def cache_finding(self, finding):
        with self.database.session() as session:
            record = Finding(**finding)
            session.add(record)
            session.flush()
            return {
                "id": record.id,
                "case_id": record.case_id,
                "title": record.title,
                "status": record.status,
                "path": record.path,
                "created_at": record.created_at.astimezone(timezone.utc).isoformat(),
                "updated_at": record.updated_at.astimezone(timezone.utc).isoformat(),
            }
