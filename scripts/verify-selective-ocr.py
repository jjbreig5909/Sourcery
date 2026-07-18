import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from sourcery.config import get_settings
from sourcery.database import Database
from sourcery.jobs import JobQueue
from sourcery.repository import Repository


COVERAGE_CATEGORIES = (
    "unclassified_pages",
    "native_searchable_pages",
    "ocr_searchable_pages",
    "pending_ocr_pages",
    "quarantined_ocr_pages",
    "failed_ocr_pages",
    "blank_pages",
)
SEARCH_QUERY = "P4Y aircraft frontier"
QUARANTINED_SEARCH_PROBE = "quarantineonlytoken"
MAX_ASSET_BYTES = 128 * 1024 * 1024
MAX_FINDING_BYTES = 1024 * 1024
MAX_INPUT_BYTES = 64 * 1024
HASH_CHUNK_BYTES = 1024 * 1024


def _contained_path(root: Path, relative_path: str | Path, *, label: str) -> tuple[Path, str]:
    root = Path(root).resolve()
    supplied = Path(relative_path)
    candidate = supplied.resolve() if supplied.is_absolute() else (root / supplied).resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise AssertionError(f"{label} must remain beneath its configured root") from error
    assert candidate.is_file(), f"{label} is missing"
    return candidate, str(relative)


def _stream_sha256(path: Path, *, expected_size: int) -> str:
    assert 0 < expected_size <= MAX_ASSET_BYTES, "Asset byte size exceeds the bounded verifier limit"
    assert path.stat().st_size == expected_size, "Asset byte size does not match provenance"
    digest = hashlib.sha256()
    bytes_read = 0
    with path.open("rb") as source:
        while chunk := source.read(min(HASH_CHUNK_BYTES, expected_size - bytes_read + 1)):
            bytes_read += len(chunk)
            assert bytes_read <= expected_size, "Asset grew while it was being verified"
            digest.update(chunk)
    assert bytes_read == expected_size, "Asset byte size changed while it was being verified"
    return digest.hexdigest()


def _read_bounded_text(path: Path) -> str:
    with path.open("rb") as source:
        payload = source.read(MAX_FINDING_BYTES + 1)
    assert len(payload) <= MAX_FINDING_BYTES, "Finding exceeds the bounded verifier limit"
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise AssertionError("Finding is not valid UTF-8 Markdown") from error


def verify_case(
    repository,
    case_id: str,
    *,
    expected_document_id: str,
    expected_page_id: str,
    finding_path: str | Path,
    raw_dir: str | Path,
    findings_dir: str | Path,
    operations,
    now: datetime | None = None,
) -> dict:
    case = repository.get_case(case_id)
    assert case is not None, f"Unknown Case: {case_id}"

    coverage = repository.get_case_coverage(case_id)
    assert coverage is not None, "Case coverage is missing"
    category_total = sum(coverage.get(key, 0) for key in COVERAGE_CATEGORIES)
    assert category_total == coverage.get("known_pages"), (
        "coverage categories do not reconcile to known Pages"
    )
    assert coverage["known_pages"] == 7, "NARA proof must contain exactly seven Pages"
    assert coverage["known_documents"] == coverage["processed_documents"] == 1, (
        "NARA proof Document is not fully processed"
    )
    assert coverage["failed_captures"] == 0, "NARA proof contains a failed Capture"

    document = repository.get_document(expected_document_id)
    assert document is not None, f"Unknown expected Document: {expected_document_id}"
    assert document["id"] == expected_document_id, "Verifier resolved the wrong expected Document"
    assert document["case_id"] == case_id, "Expected Document does not belong to the Case"
    assert document["status"] == "processed", "Expected Document is not processed"
    assert document["page_count"] == coverage["known_pages"] == 7, "Document Page count does not reconcile"

    provenance = repository.inspect_provenance(expected_document_id)
    assert provenance is not None, "Expected Document provenance is missing"
    capture = provenance["capture"]
    asset = provenance["asset"]
    source = provenance.get("source") or {}
    assert capture["outcome"] == "succeeded", "Capture did not succeed"
    assert capture["url"].startswith("https://www.archives.gov/"), "Capture is outside the approved NARA host"
    assert capture["referrer"] == "https://www.archives.gov/declassification/iscap/releases", (
        "Capture referrer is not the approved NARA release page"
    )
    assert capture.get("completed_at"), "Capture acquisition timestamp is missing"
    assert source.get("publisher") == "National Archives and Records Administration", (
        "Source publisher is not NARA"
    )
    assert asset["media_type"] == "application/pdf", "Asset media type is not PDF"
    assert asset["sha256"] == document["asset_sha256"], "Document and provenance Asset hashes differ"

    asset_path, _asset_relative_path = _contained_path(
        Path(raw_dir), asset["storage_path"], label="Asset path"
    )
    observed_sha256 = _stream_sha256(asset_path, expected_size=asset["byte_size"])
    assert observed_sha256 == asset["sha256"], "Asset SHA-256 does not match immutable provenance"

    page = repository.get_page(expected_page_id)
    assert page is not None, f"Unknown expected Page: {expected_page_id}"
    assert page["id"] == expected_page_id, "Verifier resolved the wrong expected Page"
    assert page["case_id"] == case_id, "Expected Page does not belong to the Case"
    assert page["document_id"] == expected_document_id, "Expected Page does not belong to the expected Document"
    assert page["page_number"] == 1, "Expected citation must resolve to page 1"
    assert page["asset_sha256"] == observed_sha256, "Page and immutable Asset hashes differ"
    assert page["quality_status"] == "ocr_searchable", "Page 1 is not accepted OCR"
    assert page["search_text_source"] == "ocr", "Page 1 does not use the accepted OCR source"
    assert page.get("ocr_confidence") is not None, "Page 1 has no OCR confidence"
    assert page.get("ocr_artifact_path"), "Page 1 has no derived OCR artifact receipt"
    assert page["lightbox_url"].endswith(f"/lightbox/pages/{expected_page_id}"), (
        "Page 1 Lightbox URL does not resolve the expected Page"
    )
    assert page["asset_url"].endswith(f"/assets/{observed_sha256}"), (
        "Page 1 original URL does not resolve the immutable Asset"
    )

    processing = page.get("processing") or []
    assert len(processing) == 1, "Page 1 must expose one selected processing receipt"
    selected_run = processing[0]
    assert selected_run.get("tool") == "tesseract", "Page 1 selected receipt is not Tesseract OCR"
    assert selected_run.get("outcome") == "succeeded", "Page 1 selected OCR receipt did not succeed"
    assert (selected_run.get("configuration") or {}).get("profile_hash"), "Page 1 OCR profile hash is missing"
    assert (selected_run.get("artifacts") or {}).get("receipt_sha256"), "Page 1 artifact hash is missing"

    search_results = repository.search(case_id=case_id, query=SEARCH_QUERY, limit=10)
    search_match = next(
        (
            result
            for result in search_results
            if result.get("result_type") == "source_passage"
            and result.get("page_id") == expected_page_id
            and result.get("document_id") == expected_document_id
        ),
        None,
    )
    assert search_match is not None, "The approved P4Y search did not resolve Page 1"
    assert search_match.get("text_source") == "ocr", "The approved search result is not OCR-derived"
    assert search_match.get("ocr_confidence") is not None, "The approved search result has no OCR confidence"
    assert search_match.get("quality_status") == "ocr_searchable", "The approved search result is not searchable OCR"

    quarantined_results = repository.search(
        case_id=case_id,
        query=QUARANTINED_SEARCH_PROBE,
        limit=10,
    )
    quarantined_source_results = [
        result for result in quarantined_results if result.get("result_type") == "source_passage"
    ]
    assert not quarantined_source_results, "An OCR-quarantined token leaked into ordinary search"

    finding_file, finding_relative_path = _contained_path(
        Path(findings_dir), finding_path, label="Finding path"
    )
    finding_markdown = _read_bounded_text(finding_file)
    assert expected_page_id in finding_markdown, "Finding does not cite the expected Page"
    assert observed_sha256 in finding_markdown, "Finding does not preserve the cited Asset SHA-256"

    assert operations is not None, "OCR job accounting is not configured"
    pulse = operations.get_case_pulse(case_id)
    assert pulse is not None, "Case Pulse is missing"
    ocr_jobs = pulse.get("ocr_jobs") or {}
    pending_jobs = sum(ocr_jobs.get(key, 0) for key in ("queued", "leased", "retrying"))
    assert pending_jobs == 0, "OCR proof snapshot still has pending jobs"
    assert ocr_jobs.get("failed", 0) == 0, "OCR proof snapshot has failed jobs"

    generated_at = now or datetime.now(timezone.utc)
    if generated_at.tzinfo is None:
        generated_at = generated_at.replace(tzinfo=timezone.utc)
    timestamp = generated_at.astimezone(timezone.utc).isoformat()
    return {
        "passed": True,
        "identifiers": {
            "case_id": case_id,
            "document_id": expected_document_id,
            "page_id": expected_page_id,
        },
        "asset": {
            "sha256": observed_sha256,
            "byte_size": asset["byte_size"],
            "media_type": asset["media_type"],
        },
        "coverage": {key: coverage[key] for key in ("known_pages", *COVERAGE_CATEGORIES)},
        "page": {
            "page_number": page["page_number"],
            "quality_status": page["quality_status"],
            "text_source": page["search_text_source"],
            "ocr_confidence": page["ocr_confidence"],
            "artifact_path": page["ocr_artifact_path"],
            "artifact_receipt_sha256": selected_run["artifacts"]["receipt_sha256"],
            "ocr_engine": selected_run["tool"],
            "ocr_engine_version": selected_run.get("version"),
            "ocr_profile_hash": selected_run["configuration"]["profile_hash"],
            "lightbox_url": page["lightbox_url"],
            "original_page_url": f"{page['asset_url']}#page=1",
        },
        "search": {
            "query": SEARCH_QUERY,
            "passage_id": search_match["passage_id"],
            "text_source": search_match["text_source"],
            "quality_status": search_match["quality_status"],
        },
        "jobs": {
            key: ocr_jobs.get(key, 0)
            for key in ("queued", "leased", "retrying", "failed", "succeeded")
        },
        "finding_path": finding_relative_path,
        "timestamp": timestamp,
    }


def _bounded_json(path: Path) -> dict:
    assert path.is_file(), "Verifier input JSON is missing"
    with path.open("rb") as source:
        payload = source.read(MAX_INPUT_BYTES + 1)
    assert len(payload) <= MAX_INPUT_BYTES, "Verifier input JSON is too large"
    value = json.loads(payload)
    assert isinstance(value, dict), "Verifier input JSON must contain one object"
    return value


def _arguments(argv=None):
    parser = argparse.ArgumentParser(description="Verify one bounded Sourcery selective-OCR proof")
    parser.add_argument("case_id", nargs="?")
    parser.add_argument("document_id", nargs="?")
    parser.add_argument("page_id", nargs="?")
    parser.add_argument("finding_path", nargs="?")
    parser.add_argument("--input-json", type=Path)
    return parser.parse_args(argv)


def main(
    argv=None,
    *,
    repository=None,
    operations=None,
    raw_dir=None,
    findings_dir=None,
    now=None,
) -> int:
    try:
        args = _arguments(argv)
        values = _bounded_json(args.input_json) if args.input_json else {
            "case_id": args.case_id,
            "document_id": args.document_id,
            "page_id": args.page_id,
            "finding_path": args.finding_path,
        }
        required = ("case_id", "document_id", "page_id", "finding_path")
        assert all(values.get(key) for key in required), (
            "Provide case_id, document_id, page_id, and finding_path as arguments or --input-json"
        )
        if repository is None:
            settings = get_settings()
            repository = Repository(Database(settings.database_url), base_url=settings.base_url)
            operations = JobQueue(repository.database)
            raw_dir = settings.raw_dir
            findings_dir = settings.findings_dir
        receipt = verify_case(
            repository,
            values["case_id"],
            expected_document_id=values["document_id"],
            expected_page_id=values["page_id"],
            finding_path=values["finding_path"],
            raw_dir=raw_dir,
            findings_dir=findings_dir,
            operations=operations,
            now=now,
        )
        exit_code = 0
    except AssertionError as error:
        receipt = {"passed": False, "error": str(error)[:1000]}
        exit_code = 1
    except (KeyError, ValueError, OSError) as error:
        receipt = {
            "passed": False,
            "error": f"Verification could not complete safely ({type(error).__name__})",
        }
        exit_code = 1
    print(json.dumps(receipt, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
