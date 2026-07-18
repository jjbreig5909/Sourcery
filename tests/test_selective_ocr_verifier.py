import hashlib
import importlib.util
import json
import shutil
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from sourcery.manifests import load_manifest
from sourcery.ocr import OcrProfile, OcrResult
from sourcery.ocr_artifacts import OcrArtifactStore


SCRIPT_PATH = Path("scripts/verify-selective-ocr.py")
SPEC = importlib.util.spec_from_file_location("verify_selective_ocr", SCRIPT_PATH)
assert SPEC and SPEC.loader
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)

CASE_NAME = "NARA ISCAP 2014-030 — Document 1"
QUESTION = "What aircraft interested the President, and what had happened to it?"
SOURCE_POLICY = {
    "approved_hosts": ["www.archives.gov"],
    "approved_path_prefixes": ["/files/declassification/iscap/pdf/"],
}
SOURCE_PAGE = "https://www.archives.gov/declassification/iscap/releases"
CAPTURE_URL = (
    "https://www.archives.gov/files/declassification/iscap/pdf/"
    "2014-030-document-1-release-508-complete.pdf"
)
PUBLISHER = "National Archives and Records Administration"
DOCUMENT_TITLE = "ISCAP Appeal 2014-030 — Document 1"
DOCUMENT_DATE = "1961-02-28"
ANSWER = (
    "The President was interested in the P4Y aircraft sent by the Government of the Republic of China "
    "to reprovision irregular Chinese forces after it was shot down near the Burma-Laos-Thailand frontier."
)
ASSET_BYTES = b"%PDF-1.7\nNARA selective OCR acceptance fixture\n%%EOF\n"
ASSET_SHA256 = hashlib.sha256(ASSET_BYTES).hexdigest()
OCR_PROFILE = OcrProfile()
NOW = datetime(2026, 7, 18, 16, 30, tzinfo=timezone.utc)


def _coverage_statement(coverage):
    return (
        f"Verified scope: {coverage['known_pages']} known pages; "
        f"{coverage['searchable_pages']} searchable pages "
        f"({coverage['native_searchable_pages']} native-searchable, "
        f"{coverage['ocr_searchable_pages']} OCR-searchable); "
        f"{coverage['pending_ocr_pages']} pending OCR, "
        f"{coverage['quarantined_ocr_pages']} quarantined OCR, "
        f"{coverage['failed_ocr_pages']} failed OCR, "
        f"{coverage['unclassified_pages']} unclassified, and "
        f"{coverage['blank_pages']} blank. "
        "Absence claims are limited to this one approved NARA document at verification time; "
        "no absence is claimed beyond it."
    )


class FakeRepository:
    def __init__(self, *, asset_storage_path, artifact_receipt):
        self.asset_storage_path = asset_storage_path
        self.artifact_receipt = artifact_receipt
        self.case = {
            "id": "case_nara",
            "name": CASE_NAME,
            "research_questions": [QUESTION],
            "source_policy": SOURCE_POLICY,
        }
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
        self.document = {
            "id": "doc_nara",
            "case_id": "case_nara",
            "title": DOCUMENT_TITLE,
            "source_date": DOCUMENT_DATE,
            "status": "processed",
            "page_count": 7,
            "asset_sha256": ASSET_SHA256,
        }
        self.provenance = {
            "document_id": "doc_nara",
            "capture": {
                "url": CAPTURE_URL,
                "referrer": SOURCE_PAGE,
                "completed_at": "2026-07-18T15:00:00+00:00",
                "outcome": "succeeded",
            },
            "asset": {
                "sha256": ASSET_SHA256,
                "byte_size": len(ASSET_BYTES),
                "media_type": "application/pdf",
                "storage_path": asset_storage_path,
            },
            "source": {
                "publisher": PUBLISHER,
                "source_page_url": SOURCE_PAGE,
            },
        }
        self.pages = {
            "page_nara_1": {
                "id": "page_nara_1",
                "case_id": "case_nara",
                "document_id": "doc_nara",
                "page_number": 1,
                "asset_sha256": ASSET_SHA256,
                "asset_url": f"http://sourcery:8777/assets/{ASSET_SHA256}",
                "lightbox_url": "http://sourcery:8777/lightbox/pages/page_nara_1",
                "search_text_source": "ocr",
                "quality_status": "ocr_searchable",
                "ocr_confidence": 91.2,
                "text": ANSWER,
                "ocr_text": ANSWER,
                "ocr_artifact_path": artifact_receipt.relative_path,
                "warning_codes": [],
                "processing": [{
                    "tool": "tesseract",
                    "version": "5.5.0",
                    "outcome": "succeeded",
                    "configuration": {"profile_hash": OCR_PROFILE.profile_hash, **asdict(OCR_PROFILE)},
                    "metrics": {
                        "confidence": 91.2,
                        "word_count": 31,
                        "alphanumeric_characters": sum(character.isalnum() for character in ANSWER),
                    },
                    "warnings": [],
                    "artifacts": asdict(artifact_receipt),
                }],
            },
            **{
                f"page_nara_{number}": {
                    "id": f"page_nara_{number}",
                    "case_id": "case_nara",
                    "document_id": "doc_nara",
                    "page_number": number,
                    "quality_status": "ocr_searchable",
                    "ocr_text": f"Accepted OCR page {number}",
                }
                for number in range(2, 8)
            },
        }
        self.search_calls = []
        self.leaks = set()
        self.search_text_override = None

    def configure_quarantined_page(self, page_number=2):
        page_id = f"page_nara_{page_number}"
        self.pages[page_id].update({
            "quality_status": "ocr_quarantined",
            "ocr_text": "Retained quarantine phrase from weak archival OCR",
        })
        self.coverage.update({
            "searchable_pages": 6,
            "unsearchable_pages": 1,
            "ocr_searchable_pages": 6,
            "quarantined_ocr_pages": 1,
        })
        return page_id

    def get_case(self, case_id):
        return dict(self.case) if case_id == "case_nara" else None

    def get_case_coverage(self, case_id):
        assert case_id == "case_nara"
        return dict(self.coverage)

    def get_document(self, document_id):
        return self._document_projection(document_id)

    def get_document_verification_projection(self, document_id, *, max_pages):
        assert max_pages == 7
        return self._document_projection(document_id)

    def _document_projection(self, document_id):
        if document_id != "doc_nara":
            return None
        return {
            **self.document,
            "pages": [
                {
                    "id": page["id"],
                    "page_number": page["page_number"],
                    "quality_status": page["quality_status"],
                }
                for page in sorted(self.pages.values(), key=lambda item: item["page_number"])
            ],
        }

    def inspect_provenance(self, document_id):
        return self.provenance if document_id == "doc_nara" else None

    def get_page(self, page_id):
        page = self.pages.get(page_id)
        return dict(page) if page else None

    def _search_result(self, page_id):
        page = self.pages[page_id]
        return {
            "result_type": "source_passage",
            "passage_id": f"passage_{page_id}",
            "page_id": page_id,
            "document_id": "doc_nara",
            "page_number": page["page_number"],
            "text_source": "ocr",
            "ocr_confidence": 91.2,
            "quality_status": page["quality_status"],
            "warning_codes": page.get("warning_codes", []),
            "text": (
                self.search_text_override
                if self.search_text_override is not None
                else page.get("text", "").strip()[:1200]
            ),
            "lightbox_url": f"http://sourcery:8777/lightbox/pages/{page_id}",
        }

    def search(self, *, case_id, query, limit):
        assert case_id == "case_nara"
        assert limit <= 10
        self.search_calls.append(("ordinary", query))
        if query == "P4Y aircraft frontier":
            return [self._search_result("page_nara_1")]
        return [self._search_result(page_id) for method, page_id in self.leaks if method == "ordinary"]

    def search_exact(self, *, case_id, phrase, limit):
        assert case_id == "case_nara"
        assert limit <= 10
        self.search_calls.append(("exact", phrase))
        return [self._search_result(page_id) for method, page_id in self.leaks if method == "exact"]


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


def _write_finding(
    path,
    *,
    case_id="case_nara",
    question=QUESTION,
    citation_page_id="page_nara_1",
    citation_document_id="doc_nara",
    citation_asset_sha256=ASSET_SHA256,
    assessment=ANSWER,
    coverage=None,
):
    if coverage is None:
        coverage = _coverage_statement({
            "known_pages": 7,
            "searchable_pages": 7,
            "native_searchable_pages": 0,
            "ocr_searchable_pages": 7,
            "pending_ocr_pages": 0,
            "quarantined_ocr_pages": 0,
            "failed_ocr_pages": 0,
            "unclassified_pages": 0,
            "blank_pages": 0,
        })
    front_matter = {
        "id": "finding_nara",
        "case": case_id,
        "research_question": question,
        "citations": [{
            "page_id": citation_page_id,
            "document_id": citation_document_id,
            "page_number": 1,
            "asset_sha256": citation_asset_sha256,
        }],
    }
    path.write_text(
        "\n".join((
            "---",
            yaml.safe_dump(front_matter, sort_keys=False).strip(),
            "---",
            "",
            "# NARA exact-page Finding",
            "",
            "## Current assessment",
            "",
            assessment,
            "",
            "## Coverage limitations",
            "",
            coverage,
            "",
        )),
        encoding="utf-8",
    )


@pytest.fixture
def verifier_fixture(tmp_path):
    raw_dir = tmp_path / "raw"
    asset_relative_path = Path("sha256") / ASSET_SHA256[:2] / ASSET_SHA256[2:4] / f"{ASSET_SHA256}.pdf"
    asset_path = raw_dir / asset_relative_path
    asset_path.parent.mkdir(parents=True)
    asset_path.write_bytes(ASSET_BYTES)

    derived_dir = tmp_path / "derived"
    ocr_result = OcrResult(
        text=ANSWER,
        tsv=(
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t91.2\tP4Y\n"
        ),
        confidence=91.2,
        word_count=31,
        alphanumeric_characters=sum(character.isalnum() for character in ANSWER),
        status="ocr_searchable",
        warnings=(),
        engine="tesseract",
        engine_version="5.5.0",
    )
    artifact_receipt = OcrArtifactStore(derived_dir).publish(
        ASSET_SHA256, 1, OCR_PROFILE, ocr_result
    )

    findings_dir = tmp_path / "findings"
    finding_relative_path = Path("cases/nara/findings/finding_nara.md")
    finding_path = findings_dir / finding_relative_path
    finding_path.parent.mkdir(parents=True)
    _write_finding(finding_path)

    return {
        "repository": FakeRepository(
            asset_storage_path=str(asset_relative_path),
            artifact_receipt=artifact_receipt,
        ),
        "operations": FakeOperations(),
        "raw_dir": raw_dir,
        "derived_dir": derived_dir,
        "findings_dir": findings_dir,
        "finding_path": finding_relative_path,
        "artifact_dir": derived_dir / artifact_receipt.relative_path,
        "artifact_receipt": artifact_receipt,
    }


def _verify(fixture):
    return VERIFIER.verify_case(
        fixture["repository"],
        "case_nara",
        expected_document_id="doc_nara",
        expected_page_id="page_nara_1",
        finding_path=fixture["finding_path"],
        raw_dir=fixture["raw_dir"],
        derived_dir=fixture["derived_dir"],
        findings_dir=fixture["findings_dir"],
        operations=fixture["operations"],
        now=NOW,
    )


def _rewrite_artifact_receipt(fixture, mutate):
    receipt_path = fixture["artifact_dir"] / "receipt.json"
    payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    mutate(payload)
    receipt_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    receipt_path.write_bytes(receipt_bytes)
    fixture["repository"].pages["page_nara_1"]["processing"][0]["artifacts"][
        "receipt_sha256"
    ] = hashlib.sha256(receipt_bytes).hexdigest()


def _replace_ocr_artifact(fixture, text):
    shutil.rmtree(fixture["artifact_dir"])
    result = OcrResult(
        text=text,
        tsv=(
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t91.2\tP4Y\n"
        ),
        confidence=91.2,
        word_count=len(text.split()),
        alphanumeric_characters=sum(character.isalnum() for character in text),
        status="ocr_searchable",
        warnings=(),
        engine="tesseract",
        engine_version="5.5.0",
    )
    receipt = OcrArtifactStore(fixture["derived_dir"]).publish(
        ASSET_SHA256, 1, OCR_PROFILE, result
    )
    fixture["artifact_receipt"] = receipt
    fixture["artifact_dir"] = fixture["derived_dir"] / receipt.relative_path
    page = fixture["repository"].pages["page_nara_1"]
    page.update({
        "text": text,
        "ocr_text": text,
        "ocr_artifact_path": receipt.relative_path,
    })
    page["processing"][0]["artifacts"] = asdict(receipt)
    page["processing"][0]["metrics"].update({
        "word_count": result.word_count,
        "alphanumeric_characters": result.alphanumeric_characters,
    })


def test_nara_manifest_has_one_exact_approved_document():
    manifest = load_manifest(Path("cases/nara-iscap-2014-030/seed.json"))
    assert manifest["case"]["name"] == CASE_NAME
    assert manifest["case"]["research_questions"] == [QUESTION]
    assert manifest["case"]["source_policy"] == SOURCE_POLICY
    assert manifest["source"] == {
        "name": "NARA ISCAP releases",
        "publisher": PUBLISHER,
        "source_type": "official_repository",
        "source_page_url": SOURCE_PAGE,
    }
    assert manifest["documents"] == [{
        "title": DOCUMENT_TITLE,
        "source_date": DOCUMENT_DATE,
        "url": CAPTURE_URL,
    }]
    assert manifest["research_fixture"]["question"] == QUESTION
    assert manifest["research_fixture"]["expected_page_number"] == 1


def test_verifier_returns_exact_bounded_receipt_and_hashes_real_artifacts(verifier_fixture, monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda _path: pytest.fail("verification must stream"))
    receipt = _verify(verifier_fixture)

    assert receipt["passed"] is True
    assert receipt["identifiers"] == {
        "case_id": "case_nara",
        "document_id": "doc_nara",
        "page_id": "page_nara_1",
    }
    assert receipt["asset"]["sha256"] == ASSET_SHA256
    assert receipt["page"]["artifact_receipt_sha256"] == verifier_fixture["artifact_receipt"].receipt_sha256
    assert receipt["page"]["artifact_text_sha256"] == verifier_fixture["artifact_receipt"].text_sha256
    assert receipt["page"]["artifact_tsv_sha256"] == verifier_fixture["artifact_receipt"].tsv_sha256
    assert receipt["page"]["original_page_url"] == f"http://sourcery:8777/assets/{ASSET_SHA256}#page=1"
    assert receipt["search"]["passage_id"] == "passage_page_nara_1"
    assert receipt["quarantine_checks"] == {"checked_pages": 0}
    assert receipt["finding_path"] == "cases/nara/findings/finding_nara.md"
    assert receipt["timestamp"] == "2026-07-18T16:30:00+00:00"
    assert verifier_fixture["repository"].search_calls == [("ordinary", "P4Y aircraft frontier")]


def test_verifier_uses_bounded_document_projection(verifier_fixture, monkeypatch):
    monkeypatch.setattr(
        verifier_fixture["repository"],
        "get_document",
        lambda _document_id: pytest.fail("unbounded get_document must not be used"),
    )
    assert _verify(verifier_fixture)["passed"] is True


def test_verifier_accepts_deterministic_1200_character_search_projection(verifier_fixture):
    long_text = ANSWER + (" retained evidence" * 100)
    _replace_ocr_artifact(verifier_fixture, long_text)
    assert len(long_text) > 1200
    assert _verify(verifier_fixture)["passed"] is True


@pytest.mark.parametrize("page_field", ["ocr_text", "text"])
def test_verifier_rejects_page_text_that_differs_from_selected_artifact(verifier_fixture, page_field):
    verifier_fixture["repository"].pages["page_nara_1"][page_field] = "Different retained text"
    with pytest.raises(AssertionError, match="text"):
        _verify(verifier_fixture)


def test_verifier_rejects_search_text_that_is_not_exact_deterministic_projection(verifier_fixture):
    verifier_fixture["repository"].search_text_override = ANSWER[:-1]
    with pytest.raises(AssertionError, match="search result text"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(
    ("receipt_field", "replacement", "message"),
    [
        ("engine", "other-ocr", "engine"),
        ("engine_version", "0.0.0", "engine version"),
        ("warnings", ["ocr_low_confidence"], "warnings"),
    ],
)
def test_verifier_rejects_receipt_processing_run_semantic_mismatch(
    verifier_fixture, receipt_field, replacement, message
):
    _rewrite_artifact_receipt(
        verifier_fixture,
        lambda payload: payload.__setitem__(receipt_field, replacement),
    )
    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


def test_verifier_rejects_receipt_metrics_mismatch(verifier_fixture):
    _rewrite_artifact_receipt(
        verifier_fixture,
        lambda payload: payload["metrics"].__setitem__("word_count", 999),
    )
    with pytest.raises(AssertionError, match="metrics"):
        _verify(verifier_fixture)


def test_verifier_rejects_processing_profile_mismatch(verifier_fixture):
    verifier_fixture["repository"].pages["page_nara_1"]["processing"][0]["configuration"][
        "language"
    ] = "fra"
    with pytest.raises(AssertionError, match="OCR profile"):
        _verify(verifier_fixture)


def test_verifier_rejects_page_warning_mismatch(verifier_fixture):
    verifier_fixture["repository"].pages["page_nara_1"]["warning_codes"] = [
        "ocr_low_confidence"
    ]
    with pytest.raises(AssertionError, match="warnings"):
        _verify(verifier_fixture)


def test_verifier_rejects_confidence_mismatch_beyond_stored_precision(verifier_fixture):
    verifier_fixture["repository"].pages["page_nara_1"]["ocr_confidence"] = 90.1
    with pytest.raises(AssertionError, match="confidence"):
        _verify(verifier_fixture)


def test_verifier_rejects_searchable_confidence_below_profile_minimum(verifier_fixture):
    page = verifier_fixture["repository"].pages["page_nara_1"]
    page["ocr_confidence"] = 74.9
    page["processing"][0]["metrics"]["confidence"] = 74.9
    _rewrite_artifact_receipt(
        verifier_fixture,
        lambda payload: payload["metrics"].__setitem__("confidence", 74.9),
    )
    with pytest.raises(AssertionError, match="minimum confidence"):
        _verify(verifier_fixture)


def test_verifier_rejects_unreconciled_coverage(verifier_fixture):
    verifier_fixture["repository"].coverage["native_searchable_pages"] = 1
    with pytest.raises(AssertionError, match="coverage categories"):
        _verify(verifier_fixture)


def test_verifier_rejects_searchable_count_that_disagrees_with_quality_categories(
    verifier_fixture
):
    coverage = verifier_fixture["repository"].coverage
    coverage["searchable_pages"] = 6
    _write_finding(
        verifier_fixture["findings_dir"] / verifier_fixture["finding_path"],
        coverage=_coverage_statement(coverage),
    )
    with pytest.raises(AssertionError, match="searchable coverage"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(
    ("filename", "message"),
    [
        ("receipt.json", "artifact receipt"),
        ("text.txt", "text.txt"),
        ("words.tsv", "words.tsv"),
    ],
)
def test_verifier_rejects_missing_derived_artifact_files(verifier_fixture, filename, message):
    (verifier_fixture["artifact_dir"] / filename).unlink()
    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


@pytest.mark.parametrize("filename", ["receipt.json", "text.txt", "words.tsv"])
def test_verifier_rejects_corrupt_derived_artifact_files(verifier_fixture, filename):
    path = verifier_fixture["artifact_dir"] / filename
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(AssertionError, match="SHA-256|canonical"):
        _verify(verifier_fixture)


def test_verifier_rejects_derived_file_symlink_outside_selected_artifact_directory(verifier_fixture):
    text_path = verifier_fixture["artifact_dir"] / "text.txt"
    outside_path = verifier_fixture["derived_dir"].parent / "outside-text.txt"
    outside_path.write_bytes(text_path.read_bytes())
    text_path.unlink()
    text_path.symlink_to(outside_path)

    with pytest.raises(AssertionError, match="beneath its configured root"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("asset_sha256", "a" * 64),
        ("page_number", 2),
        ("profile_hash", "wrong-profile"),
        ("status", "ocr_quarantined"),
    ],
)
def test_verifier_rejects_artifact_receipt_identity_mismatch(verifier_fixture, field, replacement):
    receipt_path = verifier_fixture["artifact_dir"] / "receipt.json"
    payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    payload[field] = replacement
    receipt_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    receipt_path.write_bytes(receipt_bytes)
    verifier_fixture["repository"].pages["page_nara_1"]["processing"][0]["artifacts"][
        "receipt_sha256"
    ] = hashlib.sha256(receipt_bytes).hexdigest()

    with pytest.raises(AssertionError, match=field):
        _verify(verifier_fixture)


@pytest.mark.parametrize("warning_code", ["ocr_artifact_missing", "ocr_artifact_integrity"])
def test_verifier_rejects_artifact_warning_codes(verifier_fixture, warning_code):
    verifier_fixture["repository"].pages["page_nara_1"]["warning_codes"] = [warning_code]
    with pytest.raises(AssertionError, match="artifact warning"):
        _verify(verifier_fixture)


def test_verifier_binds_exact_case_document_and_source(verifier_fixture):
    verifier_fixture["repository"].case["name"] = "Similar but wrong Case"
    with pytest.raises(AssertionError, match="Case name"):
        _verify(verifier_fixture)

    verifier_fixture["repository"].case["name"] = CASE_NAME
    verifier_fixture["repository"].document["source_date"] = "1961-03-01"
    with pytest.raises(AssertionError, match="document date"):
        _verify(verifier_fixture)

    verifier_fixture["repository"].document["source_date"] = DOCUMENT_DATE
    verifier_fixture["repository"].provenance["capture"]["url"] = "https://www.archives.gov/wrong.pdf"
    with pytest.raises(AssertionError, match="Capture URL"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(
    ("finding_change", "message"),
    [
        ({"case_id": "case_other"}, "Finding Case"),
        ({"question": "Different question"}, "research question"),
        ({"citation_document_id": "doc_other"}, "citation"),
        ({"assessment": "A vague answer without the expected facts."}, "answer substance"),
        ({"coverage": ""}, "coverage limitations"),
        ({"coverage": "Everything is covered."}, "coverage statement"),
    ],
)
def test_verifier_rejects_unstructured_or_unbound_finding(verifier_fixture, finding_change, message):
    finding = verifier_fixture["findings_dir"] / verifier_fixture["finding_path"]
    _write_finding(finding, **finding_change)
    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


def test_verifier_checks_every_actual_quarantined_page_with_retained_text(verifier_fixture):
    repository = verifier_fixture["repository"]
    page_id = repository.configure_quarantined_page()
    _write_finding(
        verifier_fixture["findings_dir"] / verifier_fixture["finding_path"],
        coverage=_coverage_statement(repository.coverage),
    )
    receipt = _verify(verifier_fixture)

    assert receipt["quarantine_checks"] == {"checked_pages": 1}
    assert repository.search_calls[0] == ("ordinary", "P4Y aircraft frontier")
    assert [method for method, _query in repository.search_calls[1:]] == ["exact", "ordinary"]
    assert all("quarantine" in query.lower() for _method, query in repository.search_calls[1:])
    assert page_id == "page_nara_2"


@pytest.mark.parametrize("method", ["exact", "ordinary"])
def test_verifier_rejects_actual_quarantined_page_search_leak(verifier_fixture, method):
    repository = verifier_fixture["repository"]
    page_id = repository.configure_quarantined_page()
    _write_finding(
        verifier_fixture["findings_dir"] / verifier_fixture["finding_path"],
        coverage=_coverage_statement(repository.coverage),
    )
    repository.leaks.add((method, page_id))
    with pytest.raises(AssertionError, match="quarantined Page"):
        _verify(verifier_fixture)


@pytest.mark.parametrize(("job_state", "message"), [("queued", "pending"), ("leased", "pending"), ("failed", "failed")])
def test_verifier_rejects_pending_or_failed_ocr_jobs(verifier_fixture, job_state, message):
    verifier_fixture["operations"].ocr_jobs[job_state] = 1
    with pytest.raises(AssertionError, match=message):
        _verify(verifier_fixture)


def test_cli_emits_exactly_one_json_receipt_line(verifier_fixture, capsys):
    exit_code = VERIFIER.main(
        ["case_nara", "doc_nara", "page_nara_1", str(verifier_fixture["finding_path"])],
        repository=verifier_fixture["repository"],
        operations=verifier_fixture["operations"],
        raw_dir=verifier_fixture["raw_dir"],
        derived_dir=verifier_fixture["derived_dir"],
        findings_dir=verifier_fixture["findings_dir"],
        now=NOW,
    )
    output = capsys.readouterr()
    assert exit_code == 0
    assert len(output.out.splitlines()) == 1
    assert json.loads(output.out)["passed"] is True
    assert output.err == ""


def test_cli_sanitizes_unexpected_service_exception_without_traceback(verifier_fixture, capsys):
    def unreachable_service(_case_id):
        raise RuntimeError("unreachable service detail must not escape")

    verifier_fixture["repository"].get_case = unreachable_service
    exit_code = VERIFIER.main(
        ["case_nara", "doc_nara", "page_nara_1", str(verifier_fixture["finding_path"])],
        repository=verifier_fixture["repository"],
        operations=verifier_fixture["operations"],
        raw_dir=verifier_fixture["raw_dir"],
        derived_dir=verifier_fixture["derived_dir"],
        findings_dir=verifier_fixture["findings_dir"],
        now=NOW,
    )
    output = capsys.readouterr()
    assert exit_code == 1
    assert len(output.out.splitlines()) == 1
    assert json.loads(output.out) == {
        "passed": False,
        "error": "Verification could not complete safely (RuntimeError)",
    }
    assert "unreachable service detail" not in output.out
    assert "Traceback" not in output.out + output.err
