import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fpdf import FPDF
from decimal import Decimal

from sqlalchemy import select, text

from sourcery.extract import PdfExtractor
from sourcery.intake import IntakeService
from sourcery.models import Asset, Capture, Document, Finding, Page, Passage, ProcessingRun
from sourcery.repository import Repository


def _two_page_pdf() -> bytes:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    pdf.add_page()
    pdf.multi_cell(w=0, text="Supply chain disruptions and strong demand placed upward pressure on inflation.")
    pdf.add_page()
    pdf.multi_cell(w=0, text="Housing services inflation remained elevated even as goods inflation declined.")
    return bytes(pdf.output())


def _ingest_two_page_report(repository, tmp_path):
    body = _two_page_pdf()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        case = repository.create_case(
            name="Extraction Fixture",
            purpose="Prove page-addressable search.",
            research_questions=["What drove inflation?"],
            source_policy={"approved_hosts": ["0.0.0.0"]},
        )
        source = repository.create_source(
            case_id=case["id"],
            name="Fixture source",
            publisher="Test publisher",
            source_page_url="https://example.test/reports",
        )
        intake = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000)
        result = intake.ingest_url(
            case_id=case["id"],
            source_id=source["id"],
            url=f"http://0.0.0.0:{server.server_address[1]}/report.pdf",
            title="Two-page inflation report",
        )
        return case, result
    finally:
        server.shutdown()
        thread.join()


def test_extraction_preserves_page_boundaries_and_records_lineage(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    case, intake = _ingest_two_page_report(repository, tmp_path)

    result = PdfExtractor(repository, raw_dir=tmp_path).extract_document(intake.document_id)
    document = repository.get_document(intake.document_id)
    first = repository.get_page(document["pages"][0]["id"])
    second = repository.get_page(document["pages"][1]["id"])

    assert result.page_count == 2
    assert result.searchable_page_count == 2
    assert "Supply chain disruptions" in first["text"]
    assert "Housing services inflation" in second["text"]
    assert first["page_number"] == 1
    assert second["page_number"] == 2
    assert first["case_id"] == case["id"]
    assert document["processing"][0]["tool"] == "pypdf"
    assert document["processing"][0]["outcome"] == "succeeded"


def test_reextract_preserves_page_ids_and_native_history(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    _case, intake = _ingest_two_page_report(repository, tmp_path)
    extractor = PdfExtractor(repository, raw_dir=tmp_path)

    first = extractor.extract_document(intake.document_id)
    first_document = repository.get_document(intake.document_id)
    page_ids = [page["id"] for page in first_document["pages"]]
    second = extractor.extract_document(intake.document_id)
    second_document = repository.get_document(intake.document_id)

    assert [page["id"] for page in second_document["pages"]] == page_ids
    assert first.page_count == second.page_count
    assert len(second_document["processing"]) == 2


def test_processed_page_count_mismatch_fails_before_writes(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    _case, intake = _ingest_two_page_report(repository, tmp_path)
    PdfExtractor(repository, raw_dir=tmp_path).extract_document(intake.document_id)
    before = repository.get_document(intake.document_id)

    with pytest.raises(RuntimeError, match="stored page count 2 differs from observed count 1"):
        repository.store_extraction(
            intake.document_id,
            pages=[{
                "page_number": 1,
                "source_label": "1",
                "native_text": "Replacement text",
                "quality_status": "native_searchable",
                "quality_signals": {"profile": "fixture"},
                "warnings": [],
            }],
            tool="pypdf",
            version="fixture",
            configuration={},
            warnings=[],
        )

    after = repository.get_document(intake.document_id)
    assert after["page_count"] == before["page_count"]
    assert after["pages"] == before["pages"]
    assert len(after["processing"]) == len(before["processing"])


def _stored_extraction_state(database, document_id):
    with database.session() as session:
        document = session.get(Document, document_id)
        pages = session.execute(
            select(
                Page.id,
                Page.page_number,
                Page.source_label,
                Page.text,
                Page.native_text,
                Page.quality_status,
                Page.quality_signals,
            )
            .where(Page.document_id == document_id)
            .order_by(Page.page_number)
        ).all()
        passages = session.execute(
            select(Passage.id, Passage.page_id, Passage.ordinal, Passage.text)
            .where(Passage.document_id == document_id)
            .order_by(Passage.page_id, Passage.ordinal)
        ).all()
        runs = session.execute(
            select(
                ProcessingRun.id,
                ProcessingRun.tool,
                ProcessingRun.outcome,
                ProcessingRun.warnings,
            )
            .where(ProcessingRun.document_id == document_id)
            .order_by(ProcessingRun.started_at, ProcessingRun.id)
        ).all()
        return {
            "document": (document.status, document.page_count),
            "pages": [tuple(row) for row in pages],
            "passages": [tuple(row) for row in passages],
            "processing_runs": [tuple(row) for row in runs],
        }


def test_failed_reextract_cannot_bypass_stored_page_count_invariant(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    _case, intake = _ingest_two_page_report(repository, tmp_path)
    PdfExtractor(repository, raw_dir=tmp_path).extract_document(intake.document_id)
    repository.record_processing_failure(
        intake.document_id,
        tool="pypdf",
        version="fixture",
        error="failed re-extraction",
    )
    before = _stored_extraction_state(database, intake.document_id)

    with pytest.raises(RuntimeError, match="stored page count 2 differs from observed count 3"):
        repository.store_extraction(
            intake.document_id,
            pages=[{
                "page_number": number,
                "source_label": str(number),
                "native_text": f"Replacement page {number}",
                "quality_status": "native_searchable",
                "quality_signals": {"profile": "fixture"},
                "warnings": [],
            } for number in (1, 2, 3)],
            tool="pypdf",
            version="fixture",
            configuration={},
            warnings=[],
        )

    assert _stored_extraction_state(database, intake.document_id) == before


def test_parser_page_count_mismatch_fails_before_storage(database, tmp_path, monkeypatch):
    repository = Repository(database, base_url="http://sourcery.test")
    _case, intake = _ingest_two_page_report(repository, tmp_path)

    class MismatchedDocument:
        page_count = 1

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    monkeypatch.setattr("sourcery.extract.fitz.open", lambda _path: MismatchedDocument())

    with pytest.raises(RuntimeError, match="pypdf page count 2 differs from PyMuPDF page count 1"):
        PdfExtractor(repository, raw_dir=tmp_path).extract_document(intake.document_id)

    document = repository.get_document(intake.document_id)
    assert document["status"] == "acquired"
    assert document["page_count"] is None
    assert document["pages"] == []
    assert document["processing"] == []


def test_postgres_fts_exact_search_and_coverage_resolve_to_pages(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    case, intake = _ingest_two_page_report(repository, tmp_path)
    PdfExtractor(repository, raw_dir=tmp_path).extract_document(intake.document_id)

    fuzzy = repository.search(case_id=case["id"], query="supply chain disruptions", limit=10)
    exact = repository.search_exact(case_id=case["id"], phrase="housing services inflation", limit=10)
    coverage = repository.get_case_coverage(case["id"])

    assert fuzzy[0]["page_number"] == 1
    assert fuzzy[0]["match_reason"] == "PostgreSQL English full-text search"
    assert fuzzy[0]["lightbox_url"].startswith("http://sourcery.test/lightbox/pages/page_")
    assert exact[0]["page_number"] == 2
    assert coverage == {
        "known_documents": 1,
        "acquired_documents": 1,
        "processed_documents": 1,
        "known_pages": 2,
        "searchable_pages": 2,
        "unsearchable_pages": 0,
        "failed_captures": 0,
        "quarantined_documents": 0,
        "searchable_percent": 100.0,
        "unclassified_pages": 0,
        "native_searchable_pages": 2,
        "ocr_searchable_pages": 0,
        "pending_ocr_pages": 0,
        "quarantined_ocr_pages": 0,
        "failed_ocr_pages": 0,
        "blank_pages": 0,
    }


def test_search_falls_back_to_trigram_for_an_ocr_transcription_error(database):
    repository = Repository(database, base_url="http://sourcery.test")
    case = repository.create_case(
        name="OCR trigram fixture",
        purpose="Prove OCR typo recovery stays page-addressable.",
        research_questions=[],
        source_policy={},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="OCR source",
        publisher="Test publisher",
        source_page_url="https://example.test/ocr",
    )
    with database.session() as session:
        capture = Capture(
            id="capture_ocr_trigram",
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/ocr.pdf",
            collector="test",
            outcome="succeeded",
        )
        asset = Asset(
            sha256="b" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path="sha256/bb/cc/ocr-trigram.pdf",
        )
        document = Document(
            id="document_ocr_trigram",
            case_id=case["id"],
            source_id=source["id"],
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="OCR trigram fixture",
            status="processed",
            page_count=1,
        )
        page = Page(
            id="page_ocr_trigram",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="Reprovision frontier evidence is readable from this archival scan.",
            ocr_text="Reprovision frontier evidence is readable from this archival scan.",
            search_text_source="ocr",
            quality_status="ocr_searchable",
            ocr_confidence=Decimal("91.1"),
            char_count=64,
        )
        passage = Passage(
            id="passage_ocr_trigram",
            page_id=page.id,
            document_id=document.id,
            case_id=case["id"],
            ordinal=1,
            text=page.text,
        )
        session.add_all((capture, asset, document, page, passage))

    results = repository.search(case_id=case["id"], query="reprovison frontier", limit=5)

    assert results[0]["page_id"] == "page_ocr_trigram"
    assert results[0]["match_reason"] == "PostgreSQL trigram word similarity fallback"
    assert results[0]["text_source"] == "ocr"
    assert results[0]["ocr_confidence"] == 91.1
    assert results[0]["quality_status"] == "ocr_searchable"
    assert results[0]["warning_codes"] == []

    with database.engine.connect() as connection:
        connection.execute(text("SET enable_seqscan = off"))
        plan = "\n".join(connection.execute(text(
            "EXPLAIN (COSTS OFF) SELECT id FROM passages "
            "WHERE 'reprovison frontier' <% text"
        )).scalars())
    assert "ix_passages_text_trgm" in plan


def test_search_caps_globally_ranked_exact_results_before_trigram_fallback(database):
    repository = Repository(database)
    case = repository.create_case(
        name="Mixed search fixture",
        purpose="Keep exact source and Finding search results ahead of fuzzy OCR recovery.",
        research_questions=[],
        source_policy={},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="Mixed source",
        publisher="Test publisher",
        source_page_url="https://example.test/mixed",
    )
    exact_text = "reprovision briefing " * 8
    fuzzy_text = "reprovison briefng from a scanned OCR page"
    with database.session() as session:
        asset = Asset(
            sha256="d" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path="sha256/dd/ee/mixed-search.pdf",
        )
        capture = Capture(
            id="capture_mixed_search",
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/mixed.pdf",
            collector="test",
            outcome="succeeded",
        )
        document = Document(
            id="document_mixed_search",
            case_id=case["id"],
            source_id=source["id"],
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="Mixed search source",
            status="processed",
            page_count=2,
        )
        exact_page = Page(
            id="page_mixed_exact",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text=exact_text,
            native_text=exact_text,
            search_text_source="native",
            quality_status="native_searchable",
            char_count=len(exact_text),
        )
        fuzzy_page = Page(
            id="page_mixed_fuzzy",
            document_id=document.id,
            page_number=2,
            source_label="2",
            text=fuzzy_text,
            ocr_text=fuzzy_text,
            search_text_source="ocr",
            quality_status="ocr_searchable",
            ocr_confidence=Decimal("90.0"),
            char_count=len(fuzzy_text),
        )
        session.add_all((
            asset,
            capture,
            document,
            exact_page,
            fuzzy_page,
            Passage(
                id="passage_mixed_exact",
                page_id=exact_page.id,
                document_id=document.id,
                case_id=case["id"],
                ordinal=1,
                text=exact_text,
            ),
            Passage(
                id="passage_mixed_fuzzy",
                page_id=fuzzy_page.id,
                document_id=document.id,
                case_id=case["id"],
                ordinal=1,
                text=fuzzy_text,
            ),
            Finding(
                id="finding_mixed_exact",
                case_id=case["id"],
                title="Prior analysis",
                question="What does the evidence show?",
                status="draft",
                current_assessment="A reprovision briefing exists.",
                content="A reprovision briefing exists.",
                path="findings/mixed-search.md",
                citations=[],
                counterevidence=[],
                coverage_limitations="Fixture only.",
                authoring_agent="test",
            ),
        ))

    results = repository.search(case_id=case["id"], query="reprovision briefing", limit=2)

    assert [result["result_type"] for result in results] == ["source_passage", "finding"]
    assert results[0]["match_reason"] == "PostgreSQL English full-text search"
    assert results[1]["match_reason"] == "PostgreSQL English full-text search over prior Finding"
    assert results[0]["score"] >= results[1]["score"]
    assert all(result.get("page_id") != "page_mixed_fuzzy" for result in results)
