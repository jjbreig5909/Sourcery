import threading
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import yaml
from fpdf import FPDF

from sourcery.extract import PdfExtractor
from sourcery.findings import FindingService
from sourcery.intake import IntakeService
from sourcery.repository import Repository


def _evidence_page(repository, raw_dir):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="Supply disruptions initially drove inflation higher.")
    body = bytes(pdf.output())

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
            name="Finding Fixture",
            purpose="Test durable research memory.",
            research_questions=["What drove inflation?"],
            source_policy={"approved_hosts": ["0.0.0.0"]},
        )
        source = repository.create_source(
            case_id=case["id"],
            name="Fixture source",
            publisher="Test publisher",
            source_page_url="https://example.test",
        )
        intake = IntakeService(repository, raw_dir=raw_dir, max_download_bytes=1_000_000).ingest_url(
            case_id=case["id"],
            source_id=source["id"],
            url=f"http://0.0.0.0:{server.server_address[1]}/finding.pdf",
            title="Finding evidence",
        )
        PdfExtractor(repository, raw_dir=raw_dir).extract_document(intake.document_id)
        page_id = repository.get_document(intake.document_id)["pages"][0]["id"]
        return case, page_id
    finally:
        server.shutdown()
        thread.join()


def test_finding_is_citation_validated_atomic_markdown_and_searchable(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    case, page_id = _evidence_page(repository, tmp_path / "raw")
    service = FindingService(repository, findings_dir=tmp_path / "findings")

    finding = service.create_finding(
        case_id=case["id"],
        title="Inflation's changing drivers",
        question="What drove inflation?",
        status="draft",
        current_assessment="Supply disruptions were an initial driver.",
        citations=[{"page_id": page_id, "supports": "Initial supply-side pressure"}],
        counterevidence=["This one-page fixture cannot establish persistence."],
        coverage_limitations="One of one known pages is searchable.",
        authoring_agent="Codex",
        authoring_model="gpt-5",
    )

    path = tmp_path / "findings" / finding["path"]
    markdown = path.read_text()
    front_matter = yaml.safe_load(markdown.split("---", 2)[1])
    assert path.is_file()
    assert os.stat(path).st_mode & 0o777 == 0o644
    assert not list(path.parent.glob("*.tmp"))
    assert front_matter["id"].startswith("finding_")
    assert front_matter["case"] == case["id"]
    assert front_matter["citations"][0]["page_id"] == page_id
    assert "## Current assessment" in markdown
    assert "## Evidence" in markdown
    assert "## Counterevidence" in markdown
    assert "## Coverage limitations" in markdown
    results = repository.search(case_id=case["id"], query="supply disruptions", limit=10)
    assert any(result["result_type"] == "finding" and result["finding_id"] == finding["id"] for result in results)


def test_finding_rejects_citation_outside_case(database, tmp_path):
    repository = Repository(database)
    case = repository.create_case(
        name="Empty Finding Fixture",
        purpose="Reject invented receipts.",
        research_questions=[],
        source_policy={},
    )
    service = FindingService(repository, findings_dir=tmp_path)

    with pytest.raises(ValueError, match="does not belong"):
        service.create_finding(
            case_id=case["id"],
            title="Unsupported",
            question="What happened?",
            status="draft",
            current_assessment="Unknown.",
            citations=[{"page_id": "page_invented", "supports": "Nothing"}],
            counterevidence=[],
            coverage_limitations="No pages are searchable.",
            authoring_agent="Codex",
            authoring_model="gpt-5",
        )
