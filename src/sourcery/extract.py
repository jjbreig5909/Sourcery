from dataclasses import dataclass
from pathlib import Path

import pypdf
from pypdf import PdfReader


@dataclass(frozen=True)
class ExtractionResult:
    document_id: str
    page_count: int
    searchable_page_count: int
    warnings: tuple[str, ...]


class PdfExtractor:
    def __init__(self, repository, *, raw_dir):
        self.repository = repository
        self.raw_dir = Path(raw_dir)

    def extract_document(self, document_id):
        asset = self.repository.get_document_asset(document_id)
        if asset is None:
            raise KeyError(f"Unknown document: {document_id}")
        warnings = []
        try:
            reader = PdfReader(self.raw_dir / asset["storage_path"])
            labels = reader.page_labels
            pages = []
            for index, page in enumerate(reader.pages):
                text = (page.extract_text() or "").strip()
                if not text:
                    warnings.append(f"Page {index + 1} has no embedded text and needs OCR")
                pages.append(
                    {
                        "page_number": index + 1,
                        "source_label": str(labels[index]) if index < len(labels) else str(index + 1),
                        "text": text,
                    }
                )
            self.repository.store_extraction(
                document_id,
                pages=pages,
                tool="pypdf",
                version=pypdf.__version__,
                configuration={"extraction_mode": "layout"},
                warnings=warnings,
            )
            return ExtractionResult(
                document_id=document_id,
                page_count=len(pages),
                searchable_page_count=sum(bool(page["text"]) for page in pages),
                warnings=tuple(warnings),
            )
        except Exception as error:
            self.repository.record_processing_failure(
                document_id,
                tool="pypdf",
                version=pypdf.__version__,
                error=str(error),
            )
            raise
