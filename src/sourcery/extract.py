from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz
import pypdf
from pypdf import PdfReader

from sourcery.jobs import JobQueue
from sourcery.ocr import OcrProfile
from sourcery.quality import PageQualityClassifier
from sourcery.repository import ExtractionIntegrityError


@dataclass(frozen=True)
class ExtractionResult:
    document_id: str
    page_count: int
    searchable_page_count: int
    warnings: tuple[str, ...]


class PdfExtractor:
    def __init__(
        self,
        repository,
        *,
        raw_dir,
        classifier=None,
        queue=None,
        ocr_profile=None,
    ):
        self.repository = repository
        self.raw_dir = Path(raw_dir)
        self.classifier = classifier or PageQualityClassifier()
        self.queue = queue or JobQueue(repository.database)
        self.ocr_profile = ocr_profile or OcrProfile()

    def extract_document(self, document_id):
        asset = self.repository.get_document_asset(document_id)
        if asset is None:
            raise KeyError(f"Unknown document: {document_id}")
        warnings = []
        try:
            pdf_path = self.raw_dir / asset["storage_path"]
            reader = PdfReader(pdf_path)
            with fitz.open(pdf_path) as fitz_document:
                fitz_page_count = fitz_document.page_count
            if len(reader.pages) != fitz_page_count:
                raise ExtractionIntegrityError(
                    f"Document {document_id} pypdf page count {len(reader.pages)} "
                    f"differs from PyMuPDF page count {fitz_page_count}"
                )
            labels = reader.page_labels
            pages = []
            for index, page in enumerate(reader.pages):
                text = (page.extract_text() or "").strip()
                decision = self.classifier.classify(pdf_path, index + 1, text)
                warnings.extend(decision.warnings)
                pages.append(
                    {
                        "page_number": index + 1,
                        "source_label": str(labels[index]) if index < len(labels) else str(index + 1),
                        "native_text": text,
                        "quality_status": decision.status,
                        "quality_signals": decision.signals,
                        "warnings": list(decision.warnings),
                        "reason": decision.reason,
                        "requested_ocr_profile_hash": self.ocr_profile.profile_hash,
                    }
                )
            receipt = self.repository.store_extraction(
                document_id,
                pages=pages,
                tool="pypdf",
                version=pypdf.__version__,
                configuration={"extraction_mode": "layout"},
                warnings=warnings,
            )
        except ExtractionIntegrityError:
            raise
        except Exception as error:
            self.repository.record_processing_failure(
                document_id,
                tool="pypdf",
                version=pypdf.__version__,
                error=str(error),
            )
            raise
        page_by_number = {page["page_number"]: page for page in receipt["pages"]}
        candidates = set(receipt["ocr_candidate_page_ids"])
        for extracted in pages:
            stored = page_by_number[extracted["page_number"]]
            if stored["id"] in candidates:
                self.queue.enqueue_ocr_page(
                    page_id=stored["id"],
                    case_id=asset["case_id"],
                    source_id=asset["source_id"],
                    profile_hash=self.ocr_profile.profile_hash,
                    reason=extracted["reason"],
                )
        return ExtractionResult(
            document_id=document_id,
            page_count=len(pages),
            searchable_page_count=sum(
                page["quality_status"] in {"native_searchable", "ocr_searchable"}
                for page in receipt["pages"]
            ),
            warnings=tuple(warnings),
        )

    def reclassify_case(self, case_id, enqueue_ocr=False) -> dict:
        previous_counts = Counter()
        new_counts = Counter()
        created_jobs = 0
        reused_jobs = 0
        inputs = self.repository.get_case_reclassification_inputs(case_id)
        for document in inputs:
            pdf_path = self.raw_dir / document["storage_path"]
            with fitz.open(pdf_path) as fitz_document:
                observed_count = fitz_document.page_count
            if observed_count != len(document["pages"]):
                raise ExtractionIntegrityError(
                    f"Document {document['document_id']} stored page count {len(document['pages'])} "
                    f"differs from observed count {observed_count}"
                )
            pages = []
            reasons = {}
            schedule_accepted = set()
            for page in document["pages"]:
                previous_counts[page["quality_status"]] += 1
                decision = self.classifier.classify(
                    pdf_path, page["page_number"], page["native_text"]
                )
                reasons[page["page_number"]] = decision.reason
                if (
                    decision.status == "ocr_pending"
                    and page["quality_status"] == "ocr_searchable"
                    and page["ocr_profile_hash"] is not None
                    and page["ocr_profile_hash"] != self.ocr_profile.profile_hash
                ):
                    schedule_accepted.add(page["id"])
                pages.append({
                    "page_number": page["page_number"],
                    "source_label": page["source_label"],
                    "native_text": page["native_text"],
                    "quality_status": decision.status,
                    "quality_signals": decision.signals,
                    "warnings": list(decision.warnings),
                    "requested_ocr_profile_hash": self.ocr_profile.profile_hash,
                })
            receipt = self.repository.store_extraction(
                document["document_id"],
                pages=pages,
                tool="page-quality-classifier",
                version=self.classifier.profile.version,
                configuration={"profile_hash": self.classifier.profile.profile_hash},
                warnings=[warning for page in pages for warning in page["warnings"]],
            )
            for page in receipt["pages"]:
                new_counts[page["quality_status"]] += 1
            if enqueue_ocr:
                candidate_ids = set(receipt["ocr_candidate_page_ids"]) | schedule_accepted
                for page in receipt["pages"]:
                    if page["id"] not in candidate_ids:
                        continue
                    job = self.queue.enqueue_ocr_page(
                        page_id=page["id"],
                        case_id=document["case_id"],
                        source_id=document["source_id"],
                        profile_hash=self.ocr_profile.profile_hash,
                        reason=reasons[page["page_number"]],
                    )
                    created_jobs += int(job["created"])
                    reused_jobs += int(not job["created"])
        return {
            "case_id": case_id,
            "previous_status_counts": dict(previous_counts),
            "new_status_counts": dict(new_counts),
            "jobs": {"created": created_jobs, "reused": reused_jobs},
        }
