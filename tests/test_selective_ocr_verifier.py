import hashlib
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from sourcery.manifests import load_manifest


SCRIPT_PATH = Path("scripts/verify-selective-ocr.py")
SPEC = importlib.util.spec_from_file_location("verify_selective_ocr", SCRIPT_PATH)
assert SPEC and SPEC.loader
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)

ASSET_BYTES = b"%PDF-1.7\nNARA selective OCR acceptance fixture\n%%EOF\n"
ASSET_SHA256 = hashlib.sha256(ASSET_BYTES).hexdigest()
NOW = datetime(2026, 7, 18, 16, 30, tzinfo=timezone.utc)


class FakeRepository:
    def __init__(self, *, asset_storage_path):
        self.asset_storage_path = asset_storage_path
        self.coverage = {
            "known_documents": 1,
            "processed_documents": 1,
            "known_pages": 7,
            "searchable_pages": 7,
            "unsearchable_pages": 0,
            "failed_captures": 0,
            "quarantined_documents": 0,
            "unclassified_pages": 0,
            "native_searchable_pages": 0,
            "ocr_searchable_pages": 7,
            "pending_ocr_pages": 0,
            "quarantined_ocr_pages": 0,
            "failed_ocr_pages": 0,
            "blank_pages": 0,
        }
        self.search_calls = []
        self.quarantined_results = []

    def get_case(self, case_id):
        if case_id != "case_nara":
            return None
        return {"id": case_id, "name": "NARA ISCAP 2014-030 — Document 1"}

    def get_case_coverage(self, case_id):
        assert case_id == "case_nara"
        return dict(self.coverage)

    def get_document(self, document_id):
        if document_id != "doc_nara":
            return None
        return {
            "id": document_id,
            "case_id": "case_nara",
            "status": "processed",
            "page_count": 7,
            "asset_sha256": ASSET_SHA256,
            "pages": [{"id": "page_nara_1", "page_number": 1}],
        }

    def inspect_provenance(self, document_id):
        assert document_id == "doc_nara"
        return {
            "document_id": document_id,
            "capture": {
                "url": "https://www.archives.gov/files/declassification/iscap/pdf/2014-030-document-1-release-508-complete.pdf",
                "referrer": "https://www.archives.gov/declassification/iscap/releases",
                "completed_at": "2026-07-18T15:00:00+00:00",
                "outcome": "succeeded",
            },
            "asset": {
                "sha256": ASSET_SHA256,
                "byte_size": len(ASSET_BYTES),
                "media_type": "application/pdf",
                "storage_path": self.asset_storage_path,
            },
            "source": {
                "publisher": "National Archives and Records Administration",
                "source_page_url": "https://www.archives.gov/declassification/iscap/releases",
            },
        }

    def get_page(self, page_id):
        if page_id != "page_nara_1":
            return None
        return {
            "id": page_id,
            "case_id": "case_nara",
            "document_id": "doc_nara",
            "page_number": 1,
            "asset_sha256": ASSET_SHA256,
            "asset_url": f"http://sourcery:8777/assets/{ASSET_SHA256}",
            "lightbox_url": f"http://sourcery:8777/lightbox/pages/{page_id}",
            "search_text_source": "ocr",
            "quality_status": "ocr_searchable",
            "ocr_confidence": 91.2,
            "ocr_artifact_path": f"ocr/{ASSET_SHA256[:2]}/{ASSET_SHA256}/page-000001/profile",
            "processing": [{
                "tool": "tesseract",
                "version": "5.5.0",
                "outcome": "succeeded",
                "configuration": {"profile_hash": "profile"},
                "metrics": {"confidence": 91.2},
                "artifacts": {"receipt_sha256": "f" * 64},
            }],
        }

    def search(self, *, case_id, query, limit):
        assert case_id == "case_nara"
        assert limit <= 10
        self.search_calls.append(query)
        if query == VERIFIER.QUARANTINED_SEARCH_PROBE:
            return list(self.quarantined_results)
        assert query == "P4Y aircraft frontier"
        return [{
            "result_type": "source_passage",
            "passage_id": "passage_nara_1",
            "page_id": "page_nara_1",
            "document_id": "doc_nara",
            "page_number": 1,
            "text_source": "ocr",
            "ocr_confidence": 91.2,
            "quality_status": "ocr_searchable",
            "lightbox_url": "http://sourcery:8777/lightbox/pages/page_nara_1",
        }]


class FakeOperations:
    def __init__(self):
        self.ocr_jobs = {
            "queued": 0,
            "leased": 0,
            "retrying": 0,
            "failed": 0,
            "succeeded": 7,
            "oldest_pending_age_seconds": None,
            "succeeded_last_hour": 7,
            "quarantined_pages": 0,
        }

    def get_case_pulse(self, case_id):
        assert case_id == "case_nara"
        return {"case_id": case_id, "ocr_jobs": dict(self.ocr_jobs)}


@pytest.fixture
def verifier_fixture(tmp_path):
    raw_dir = tmp_path / "raw"
    asset_relative_path = Path("sha256") / ASSET_SHA256[:2] / ASSET_SHA256[2:4] / f"{ASSET_SHA256}.pdf"
    asset_path = raw_dir / asset_relative_path
    asset_path.parent.mkdir(parents=True)
    asset_path.write_bytes(ASSET_BYTES)
    findings_dir = tmp_path / "findings"
    finding_relative_path = Path("cases/nara/findings/finding_nara.md")
    finding_path = findings_dir / finding_relative_path
    finding_path.parent.mkdir(parents=True)
    finding_path.write_text(
        f"page_id: page_nara_1\nasset_sha256: {ASSET_SHA256}\nP4Y aircraft frontier\n",
        encoding="utf-8",
    )
    return {
        "repository": FakeRepository(asset_storage_path=str(asset_relative_path)),
        "operations": FakeOperations(),
        "raw_dir": raw_dir,
        "findings_dir": findings_dir,
        "finding_path": finding_relative_path,
    }


def _verify(fixture):
    return VERIFIER.verify_case(
        fixture["repository"],
        "case_nara",
        expected_document_id="doc_nara",
        expected_page_id="page_nara_1",
        finding_path=fixture["finding_path"],
        raw_dir=fixture["raw_dir"],
        findings_dir=fixture["findings_dir"],
        operations=fixture["operations"],
        now=NOW,
    )


def test_nara_manifest_has_one_exact_approved_document():
    path = Path("cases/nara-iscap-2014-030/seed.json")
    manifest = load_manifest(path)

    assert manifest["schema_version"] == 1
    assert manifest["case"]["name"] == "NARA ISCAP 2014-030 — Document 1"
    assert manifest["case"]["source_policy"] == {
        "approved_hosts": ["www.archives.gov"],
        "approved_path_prefixes": ["/files/declassification/iscap/pdf/"],
    }
    assert manifest["source"] == {
        "name": "NARA ISCAP releases",
        "publisher": "National Archives and Records Administration",
        "source_type": "official_repository",
        "source_page_url": "https://www.archives.gov/declassification/iscap/releases",
    }
    assert manifest["documents"] == [{
        "title": "ISCAP Appeal 2014-030 — Document 1",
        "source_date": "1961-02-28",
        "url": "https://www.archives.gov/files/declassification/iscap/pdf/2014-030-document-1-release-508-complete.pdf",
    }]
    assert manifest["research_fixture"]["question"] == (
        "What aircraft interested the President, and what had happened to it?"
    )
    assert manifest["research_fixture"]["expected_page_number"] == 1


def test_verifier_returns_bounded_page_one_receipt_without_bulk_reads(verifier_fixture, monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda _path: pytest.fail("asset hashing must stream"))

    receipt = _verify(verifier_fixture)

    assert receipt["passed"] is True
    assert receipt["identifiers"] == {
        "case_id": "case_nara",
        "document_id": "doc_nara",
        "page_id": "page_nara_1",
    }
    assert receipt["asset"] == {
        "sha256": ASSET_SHA256,
        "byte_size": len(ASSET_BYTES),
        "media_type": "application/pdf",
    }
    assert receipt["page"]["page_number"] == 1
    assert receipt["page"]["text_source"] == "ocr"
    assert receipt["page"]["ocr_confidence"] == 91.2
    assert receipt["page"]["original_page_url"] == (
        f"http://sourcery:8777/assets/{ASSET_SHA256}#page=1"
    )
    assert receipt["page"]["lightbox_url"].endswith("/lightbox/pages/page_nara_1")
    assert receipt["search"]["passage_id"] == "passage_nara_1"
    assert receipt["jobs"]["succeeded"] == 7
    assert receipt["finding_path"] == "cases/nara/findings/finding_nara.md"
    assert receipt["timestamp"] == "2026-07-18T16:30:00+00:00"
    assert verifier_fixture["repository"].search_calls == [
        "P4Y aircraft frontier",
        VERIFIER.QUARANTINED_SEARCH_PROBE,
    ]


def test_verifier_rejects_unreconciled_coverage(verifier_fixture):
    verifier_fixture["repository"].coverage["native_searchable_pages"] = 1

    with pytest.raises(AssertionError, match="coverage categories"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("page_number", 2, "page 1"),
        ("document_id", "doc_other", "expected Document"),
        ("search_text_source", "native", "OCR source"),
        ("ocr_confidence", None, "OCR confidence"),
    ],
)
def test_verifier_rejects_wrong_page_or_missing_ocr_receipt(verifier_fixture, field, value, message):
    original_get_page = verifier_fixture["repository"].get_page

    def changed_page(page_id):
        return {**original_get_page(page_id), field: value}

    verifier_fixture["repository"].get_page = changed_page

    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


def test_verifier_rejects_asset_hash_mismatch(verifier_fixture):
    asset_path = verifier_fixture["raw_dir"] / verifier_fixture["repository"].asset_storage_path
    asset_path.write_bytes(b"different bytes with same size"[:len(ASSET_BYTES)].ljust(len(ASSET_BYTES), b"!"))

    with pytest.raises(AssertionError, match="Asset SHA-256"):
        _verify(verifier_fixture)


def test_verifier_rejects_quarantined_text_in_ordinary_search(verifier_fixture):
    verifier_fixture["repository"].quarantined_results = [{
        "result_type": "source_passage",
        "page_id": "page_quarantined",
        "quality_status": "ocr_quarantined",
    }]

    with pytest.raises(AssertionError, match="quarantined"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(("job_state", "message"), [("queued", "pending"), ("leased", "pending"), ("failed", "failed")])
def test_verifier_rejects_pending_or_failed_ocr_jobs(verifier_fixture, job_state, message):
    verifier_fixture["operations"].ocr_jobs[job_state] = 1

    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


def test_verifier_rejects_missing_or_unlinked_finding(verifier_fixture):
    finding = verifier_fixture["findings_dir"] / verifier_fixture["finding_path"]
    finding.write_text("structured Finding without the expected citation", encoding="utf-8")

    with pytest.raises(AssertionError, match="Finding.*Page"):
        _verify(verifier_fixture)


def test_cli_emits_exactly_one_json_receipt_line(verifier_fixture, capsys):
    exit_code = VERIFIER.main(
        ["case_nara", "doc_nara", "page_nara_1", str(verifier_fixture["finding_path"])],
        repository=verifier_fixture["repository"],
        operations=verifier_fixture["operations"],
        raw_dir=verifier_fixture["raw_dir"],
        findings_dir=verifier_fixture["findings_dir"],
        now=NOW,
    )

    output = capsys.readouterr()
    lines = output.out.splitlines()
    assert exit_code == 0
    assert len(lines) == 1
    assert json.loads(lines[0])["passed"] is True
    assert output.err == ""


def test_cli_failure_receipt_does_not_echo_service_exception_details(verifier_fixture, capsys):
    def fail_without_leaking(_case_id):
        raise ValueError("sensitive-service-detail-must-not-escape")

    verifier_fixture["repository"].get_case = fail_without_leaking

    exit_code = VERIFIER.main(
        ["case_nara", "doc_nara", "page_nara_1", str(verifier_fixture["finding_path"])],
        repository=verifier_fixture["repository"],
        operations=verifier_fixture["operations"],
        raw_dir=verifier_fixture["raw_dir"],
        findings_dir=verifier_fixture["findings_dir"],
        now=NOW,
    )

    output = capsys.readouterr()
    lines = output.out.splitlines()
    assert exit_code == 1
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "passed": False,
        "error": "Verification could not complete safely (ValueError)",
    }
    assert "must-not-escape" not in output.out
    assert output.err == ""
