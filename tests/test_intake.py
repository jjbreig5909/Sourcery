import hashlib
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fpdf import FPDF

from sourcery.intake import IntakeRejected, IntakeService
from sourcery.repository import Repository


def _pdf_bytes(text="Immutable evidence from page one") -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text=text)
    return bytes(pdf.output())


@pytest.fixture
def evidence_server():
    pdf = _pdf_bytes()
    other_pdf = _pdf_bytes("Evidence belonging to another Case")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/report.pdf":
                body = pdf
                content_type = "application/pdf"
            elif self.path == "/other.pdf":
                body = other_pdf
                content_type = "application/pdf"
            else:
                body = b"not a pdf"
                content_type = "text/plain"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("ETag", '"fixture-v1"')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("0.0.0.0", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{server.server_address[0]}:{server.server_address[1]}", pdf
    finally:
        server.shutdown()
        thread.join()


def _case_and_source(repository):
    case = repository.create_case(
        name="Intake Fixture",
        purpose="Test immutable acquisition.",
        research_questions=[],
        source_policy={"approved_hosts": ["0.0.0.0"]},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="Fixture source",
        publisher="Test publisher",
        source_page_url="https://example.test/reports",
    )
    return case, source


def test_pdf_is_hashed_stored_read_only_and_deduplicated(database, tmp_path, evidence_server):
    base_url, pdf = evidence_server
    repository = Repository(database)
    case, source = _case_and_source(repository)
    intake = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000)

    first = intake.ingest_url(
        case_id=case["id"],
        source_id=source["id"],
        url=f"{base_url}/report.pdf",
        title="Fixture report",
    )
    stored = tmp_path / first.storage_path
    initial_mtime = stored.stat().st_mtime_ns
    second = intake.ingest_url(
        case_id=case["id"],
        source_id=source["id"],
        url=f"{base_url}/report.pdf",
        title="Fixture report duplicate capture",
    )

    assert first.asset_sha256 == hashlib.sha256(pdf).hexdigest()
    assert stored.read_bytes() == pdf
    assert os.stat(stored).st_mode & 0o777 == 0o444
    assert first.deduplicated is False
    assert second.deduplicated is True
    assert stored.stat().st_mtime_ns == initial_mtime
    provenance = repository.inspect_provenance(first.document_id)
    assert provenance["capture"]["url"].endswith("/report.pdf")
    assert provenance["capture"]["response_metadata"]["etag"] == '"fixture-v1"'
    assert provenance["asset"]["sha256"] == first.asset_sha256


def test_source_title_is_preserved_when_it_exceeds_legacy_varchar_limit(database, tmp_path, evidence_server):
    base_url, _pdf = evidence_server
    repository = Repository(database)
    case, source = _case_and_source(repository)
    intake = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000)
    source_title = "Federal Register evidence " + ("with a complete source title " * 25)

    result = intake.ingest_url(
        case_id=case["id"],
        source_id=source["id"],
        url=f"{base_url}/report.pdf",
        title=source_title,
    )

    assert repository.get_document(result.document_id)["title"] == source_title


def test_case_asset_listing_excludes_other_cases(database, tmp_path, evidence_server):
    base_url, _pdf = evidence_server
    repository = Repository(database)
    first_case, first_source = _case_and_source(repository)
    first = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000).ingest_url(
        case_id=first_case["id"],
        source_id=first_source["id"],
        url=f"{base_url}/report.pdf",
        title="First Case evidence",
    )
    second_case = repository.create_case(
        name="Other Case",
        purpose="Prove verification scoping.",
        research_questions=[],
        source_policy={"approved_hosts": ["0.0.0.0"]},
    )
    second_source = repository.create_source(
        case_id=second_case["id"],
        name="Other source",
        publisher="Test publisher",
        source_page_url="https://example.test/other",
    )
    second = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000).ingest_url(
        case_id=second_case["id"],
        source_id=second_source["id"],
        url=f"{base_url}/other.pdf",
        title="Other Case evidence",
    )

    assets = repository.list_case_assets(first_case["id"])

    assert [asset["sha256"] for asset in assets] == [first.asset_sha256]
    assert second.asset_sha256 != first.asset_sha256


def test_non_pdf_is_rejected_and_capture_failure_is_preserved(database, tmp_path, evidence_server):
    base_url, _ = evidence_server
    repository = Repository(database)
    case, source = _case_and_source(repository)
    intake = IntakeService(repository, raw_dir=tmp_path, max_download_bytes=1_000_000)

    with pytest.raises(IntakeRejected, match="PDF"):
        intake.ingest_url(
            case_id=case["id"],
            source_id=source["id"],
            url=f"{base_url}/not-pdf",
            title="Rejected fixture",
        )

    assert repository.capture_outcomes(case["id"]) == {"failed": 1}
