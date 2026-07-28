import json
import sys

import sourcery.cli as cli
from sourcery.cli import _parser, ingest_manifest


class FakeRepository:
    def __init__(self):
        self.urls = {}

    def create_case(self, **case):
        return {"id": "case_fixture", "slug": "fixture", **case}

    def create_source(self, **source):
        return {"id": "src_fixture", **source}

    def find_document_by_url(self, case_id, url):
        return self.urls.get(url)

    def get_case_coverage(self, case_id):
        return {"known_documents": len(self.urls), "processed_documents": len(self.urls)}


class FakeIntake:
    def __init__(self, repository):
        self.repository = repository

    def ingest_url(self, **document):
        result = type("Intake", (), {"document_id": "doc_fixture"})()
        self.repository.urls[document["url"]] = {"id": result.document_id, "status": "acquired"}
        return result


class FakeExtractor:
    def __init__(self):
        self.documents = []

    def extract_document(self, document_id):
        self.documents.append(document_id)


def test_ingest_manifest_creates_case_source_and_processes_each_url(tmp_path):
    manifest_path = tmp_path / "seed.json"
    manifest_path.write_text(json.dumps({
        "schema_version": 1,
        "case": {
            "name": "Fixture Case",
            "purpose": "Prove orchestration.",
            "research_questions": [],
            "source_policy": {"approved_hosts": ["example.test"], "approved_path_prefixes": ["/reports/"]},
        },
        "source": {
            "name": "Fixture source",
            "publisher": "Fixture publisher",
            "source_type": "official_repository",
            "source_page_url": "https://example.test/reports/"
        },
        "documents": [{
            "title": "Fixture report",
            "source_date": "2026-07-17",
            "url": "https://example.test/reports/fixture.pdf"
        }]
    }))
    repository = FakeRepository()
    extractor = FakeExtractor()

    result = ingest_manifest(
        manifest_path,
        repository=repository,
        intake=FakeIntake(repository),
        extractor=extractor,
    )

    assert result["case_id"] == "case_fixture"
    assert result["ingested_documents"] == 1
    assert result["reused_documents"] == 0
    assert extractor.documents == ["doc_fixture"]


def test_configure_feed_cli_command_is_available():
    args = _parser().parse_args(["configure-feed", "cases/federal-register-2025/seed.json"])

    assert args.command == "configure-feed"
    assert str(args.path) == "cases/federal-register-2025/seed.json"


def test_worker_cli_supports_one_job_mode():
    args = _parser().parse_args(["worker", "--once"])

    assert args.command == "worker"
    assert args.once is True


def test_pulse_cli_command_is_available():
    args = _parser().parse_args(["pulse", "case_fixture"])

    assert args.command == "pulse"
    assert args.case_id == "case_fixture"


def test_reclassify_case_cli_command_supports_optional_ocr_scheduling():
    args = _parser().parse_args(["reclassify-case", "case_fixture", "--enqueue-ocr"])

    assert args.command == "reclassify-case"
    assert args.case_id == "case_fixture"
    assert args.enqueue_ocr is True


def test_request_reprocessing_cli_accepts_only_the_bounded_write_shape():
    args = _parser().parse_args([
        "request-reprocessing", "page_fixture", "--reason", "Improve citation", "--force",
    ])

    assert args.command == "request-reprocessing"
    assert args.page_id == "page_fixture"
    assert args.reason == "Improve citation"
    assert args.force is True


def test_request_reprocessing_cli_emits_one_json_receipt(monkeypatch, capsys):
    receipt = {"job": {"id": "job_fixture", "priority": 90}, "page_id": "page_fixture", "force": False}

    class FakeLibrarian:
        def __init__(self, repository, *, operations, ocr_profile):
            assert repository.__class__.__name__ == "FakeRepository"
            assert operations.database == "database"
            assert ocr_profile.profile_hash

        def request_reprocessing(self, *, page_id, reason, force):
            assert (page_id, reason, force) == ("page_fixture", "Improve citation", False)
            return receipt

    class FakeRepository:
        database = "database"

    settings = type("Settings", (), {
        "ocr_language": "eng",
        "ocr_timeout_seconds": 120,
        "ocr_render_dpi": 300,
        "ocr_min_confidence": 75.0,
    })()
    monkeypatch.setattr(cli, "_services", lambda: (settings, FakeRepository(), None, None, None))
    monkeypatch.setattr(cli, "Librarian", FakeLibrarian)
    monkeypatch.setattr(sys, "argv", ["sourcery", "request-reprocessing", "page_fixture", "--reason", "Improve citation"])

    cli.main()

    captured = capsys.readouterr()
    assert json.loads(captured.out) == receipt
    assert captured.out.count("\n") == 1
    assert captured.err == ""
