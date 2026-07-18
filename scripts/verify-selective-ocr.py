import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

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
ARTIFACT_WARNING_CODES = {"ocr_artifact_missing", "ocr_artifact_integrity"}
SEARCH_QUERY = "P4Y aircraft frontier"
PROOF_MANIFEST_PATH = (
    Path(__file__).resolve().parent.parent / "cases" / "nara-iscap-2014-030" / "seed.json"
)
MAX_ASSET_BYTES = 128 * 1024 * 1024
MAX_DERIVED_FILE_BYTES = 32 * 1024 * 1024
MAX_RECEIPT_BYTES = 64 * 1024
MAX_FINDING_BYTES = 1024 * 1024
MAX_INPUT_BYTES = 64 * 1024
HASH_CHUNK_BYTES = 1024 * 1024
MAX_QUARANTINE_PROBE_CHARACTERS = 120
ANSWER_TERMS = (
    "p4y",
    "government of the republic of china",
    "reprovision",
    "irregular chinese forces",
    "shot down",
    "burma",
    "laos",
    "thailand",
    "frontier",
)


def _contained_path(root: Path, relative_path: str | Path, *, label: str) -> tuple[Path, str]:
    root = Path(root).resolve()
    supplied = Path(relative_path)
    candidate = supplied.resolve() if supplied.is_absolute() else (root / supplied).resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise AssertionError(f"{label} must remain beneath its configured root") from error
    assert candidate.is_file(), f"{label} is missing"
    return candidate, relative.as_posix()


def _contained_directory(root: Path, relative_path: str | Path, *, label: str) -> tuple[Path, str]:
    root = Path(root).resolve()
    supplied = Path(relative_path)
    candidate = supplied.resolve() if supplied.is_absolute() else (root / supplied).resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise AssertionError(f"{label} must remain beneath its configured root") from error
    assert candidate.is_dir(), f"{label} is missing"
    return candidate, relative.as_posix()


def _read_bounded_bytes(path: Path, *, maximum_bytes: int, label: str) -> bytes:
    with path.open("rb") as source:
        payload = source.read(maximum_bytes + 1)
    assert len(payload) <= maximum_bytes, f"{label} exceeds the bounded verifier limit"
    return payload


def _read_bounded_text(path: Path, *, maximum_bytes: int, label: str) -> str:
    payload = _read_bounded_bytes(path, maximum_bytes=maximum_bytes, label=label)
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise AssertionError(f"{label} is not valid UTF-8") from error


def _stream_sha256(
    path: Path,
    *,
    maximum_bytes: int,
    label: str,
    expected_size: int | None = None,
) -> tuple[str, int]:
    stat_size = path.stat().st_size
    assert 0 <= stat_size <= maximum_bytes, f"{label} exceeds the bounded verifier limit"
    if expected_size is not None:
        assert stat_size == expected_size, f"{label} byte size does not match its receipt"
    digest = hashlib.sha256()
    bytes_read = 0
    with path.open("rb") as source:
        while chunk := source.read(HASH_CHUNK_BYTES):
            bytes_read += len(chunk)
            assert bytes_read <= maximum_bytes, f"{label} grew beyond the bounded verifier limit"
            digest.update(chunk)
    assert bytes_read == stat_size, f"{label} byte size changed while it was being verified"
    return digest.hexdigest(), bytes_read


def _load_proof_manifest() -> dict:
    payload = _read_bounded_bytes(
        PROOF_MANIFEST_PATH,
        maximum_bytes=MAX_INPUT_BYTES,
        label="NARA proof manifest",
    )
    manifest = json.loads(payload)
    assert manifest.get("schema_version") == 1, "NARA proof manifest schema is not version 1"
    assert len(manifest.get("documents") or []) == 1, "NARA proof manifest must contain one Document"
    return manifest


def _verify_artifacts(*, page: dict, selected_run: dict, derived_dir: Path) -> dict:
    artifact_warnings = ARTIFACT_WARNING_CODES.intersection(page.get("warning_codes") or [])
    assert not artifact_warnings, "Page 1 exposes an artifact warning code"

    artifact_dir, relative_path = _contained_directory(
        derived_dir,
        page["ocr_artifact_path"],
        label="OCR artifact directory",
    )
    run_artifacts = selected_run.get("artifacts") or {}
    assert run_artifacts.get("relative_path") == relative_path, (
        "ProcessingRun artifact path does not match the selected Page artifact"
    )

    receipt_path, _receipt_relative_path = _contained_path(
        artifact_dir,
        "receipt.json",
        label="OCR artifact receipt.json",
    )
    receipt_bytes = _read_bounded_bytes(
        receipt_path,
        maximum_bytes=MAX_RECEIPT_BYTES,
        label="OCR artifact receipt",
    )
    receipt_sha256 = hashlib.sha256(receipt_bytes).hexdigest()
    assert receipt_sha256 == run_artifacts.get("receipt_sha256"), (
        "OCR artifact receipt SHA-256 does not match the ProcessingRun"
    )
    try:
        receipt = json.loads(receipt_bytes)
    except json.JSONDecodeError as error:
        raise AssertionError("OCR artifact receipt is not valid JSON") from error
    canonical_receipt = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert receipt_bytes == canonical_receipt, "OCR artifact receipt.json is not canonical"

    profile_hash = (selected_run.get("configuration") or {}).get("profile_hash")
    expected_identity = {
        "asset_sha256": page["asset_sha256"],
        "page_number": page["page_number"],
        "profile_hash": profile_hash,
        "status": page["quality_status"],
    }
    for field, expected in expected_identity.items():
        assert receipt.get(field) == expected, f"OCR artifact receipt {field} does not match the Page"

    observed_hashes = {}
    artifact_text = None
    for filename, receipt_field, run_field in (
        ("text.txt", "text_sha256", "text_sha256"),
        ("words.tsv", "tsv_sha256", "tsv_sha256"),
    ):
        path, _file_relative_path = _contained_path(
            artifact_dir,
            filename,
            label=f"OCR artifact {filename}",
        )
        observed_sha256, _size = _stream_sha256(
            path,
            maximum_bytes=MAX_DERIVED_FILE_BYTES,
            label=f"OCR artifact {filename}",
        )
        assert observed_sha256 == receipt.get(receipt_field), (
            f"OCR artifact {filename} SHA-256 does not match receipt.json"
        )
        assert observed_sha256 == run_artifacts.get(run_field), (
            f"OCR artifact {filename} SHA-256 does not match the ProcessingRun"
        )
        if filename == "text.txt":
            artifact_text = _read_bounded_text(
                path,
                maximum_bytes=MAX_DERIVED_FILE_BYTES,
                label="OCR artifact text.txt",
            )
            assert hashlib.sha256(artifact_text.encode("utf-8")).hexdigest() == observed_sha256, (
                "OCR artifact text.txt changed while it was being decoded"
            )
        observed_hashes[receipt_field] = observed_sha256
    assert artifact_text is not None, "OCR artifact text.txt is missing"
    return {
        **receipt,
        **observed_hashes,
        "receipt_sha256": receipt_sha256,
        "decoded_text": artifact_text,
    }


def _stored_confidence(value, *, label: str) -> float:
    assert isinstance(value, (int, float)) and not isinstance(value, bool), f"{label} is not numeric"
    return round(float(value), 1)


def _expected_coverage_statement(coverage: dict) -> str:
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


def _parse_finding(markdown: str) -> tuple[dict, str, str]:
    assert markdown.startswith("---\n"), "Finding is missing YAML front matter"
    parts = markdown.split("---", 2)
    assert len(parts) == 3, "Finding YAML front matter is incomplete"
    try:
        front_matter = yaml.safe_load(parts[1])
    except yaml.YAMLError as error:
        raise AssertionError("Finding YAML front matter is invalid") from error
    assert isinstance(front_matter, dict), "Finding YAML front matter must be an object"
    body = parts[2]
    assessment = _markdown_section(body, "Current assessment")
    coverage_limitations = _markdown_section(body, "Coverage limitations")
    return front_matter, assessment, coverage_limitations


def _markdown_section(markdown: str, heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\s*$\n(?P<section>.*?)(?=^## |\Z)",
        markdown,
        flags=re.MULTILINE | re.DOTALL,
    )
    return match.group("section").strip() if match else ""


def _quarantine_probe(ocr_text: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", ocr_text)
    assert words, "OCR-quarantined Page has no bounded probe token in retained OCR text"
    probe = " ".join(words[:8])[:MAX_QUARANTINE_PROBE_CHARACTERS].strip()
    assert probe, "OCR-quarantined Page has no retained OCR probe"
    return probe


def _source_page_ids(results: list[dict]) -> set[str]:
    return {
        result["page_id"]
        for result in results
        if result.get("result_type") == "source_passage" and result.get("page_id")
    }


def verify_case(
    repository,
    case_id: str,
    *,
    expected_document_id: str,
    expected_page_id: str,
    finding_path: str | Path,
    raw_dir: str | Path,
    derived_dir: str | Path,
    findings_dir: str | Path,
    operations,
    now: datetime | None = None,
) -> dict:
    manifest = _load_proof_manifest()
    expected_case = manifest["case"]
    expected_source = manifest["source"]
    expected_document = manifest["documents"][0]
    expected_question = manifest["research_fixture"]["question"]

    case = repository.get_case(case_id)
    assert case is not None, f"Unknown Case: {case_id}"
    assert case.get("name") == expected_case["name"], "Case name does not match the checked-in proof"
    assert case.get("research_questions") == [expected_question], (
        "Case research question does not match the checked-in proof"
    )
    assert case.get("source_policy") == expected_case["source_policy"], (
        "Case source policy does not match the checked-in proof"
    )

    coverage = repository.get_case_coverage(case_id)
    assert coverage is not None, "Case coverage is missing"
    category_total = sum(coverage.get(key, 0) for key in COVERAGE_CATEGORIES)
    assert category_total == coverage.get("known_pages"), (
        "coverage categories do not reconcile to known Pages"
    )
    searchable_categories = (
        coverage.get("native_searchable_pages", 0)
        + coverage.get("ocr_searchable_pages", 0)
    )
    assert coverage.get("searchable_pages") == searchable_categories, (
        "searchable coverage does not reconcile to native and OCR searchable Pages"
    )
    unsearchable_categories = sum(
        coverage.get(key, 0)
        for key in (
            "pending_ocr_pages",
            "quarantined_ocr_pages",
            "failed_ocr_pages",
            "unclassified_pages",
            "blank_pages",
        )
    )
    assert coverage.get("unsearchable_pages") == unsearchable_categories, (
        "unsearchable coverage does not reconcile to the bounded quality categories"
    )
    assert coverage["known_pages"] == 7, "NARA proof must contain exactly seven Pages"
    assert coverage["known_documents"] == coverage["processed_documents"] == 1, (
        "NARA proof Document is not fully processed"
    )
    assert coverage["failed_captures"] == 0, "NARA proof contains a failed Capture"

    document = repository.get_document_verification_projection(
        expected_document_id, max_pages=7
    )
    assert document is not None, f"Unknown expected Document: {expected_document_id}"
    assert document["id"] == expected_document_id, "Verifier resolved the wrong expected Document"
    assert document["case_id"] == case_id, "Expected Document does not belong to the Case"
    assert document["title"] == expected_document["title"], "Expected Document title does not match the proof"
    assert document["source_date"] == expected_document["source_date"], (
        "Expected document date does not match the proof"
    )
    assert document["status"] == "processed", "Expected Document is not processed"
    assert document["page_count"] == coverage["known_pages"] == 7, "Document Page count does not reconcile"
    document_pages = document.get("pages") or []
    assert len(document_pages) == 7, "Expected Document does not expose exactly seven bounded Pages"
    assert document.get("pages_truncated") is not True, "Expected Document exceeds the seven-Page proof bound"

    provenance = repository.inspect_provenance(expected_document_id)
    assert provenance is not None, "Expected Document provenance is missing"
    capture = provenance["capture"]
    asset = provenance["asset"]
    source = provenance.get("source") or {}
    assert capture["outcome"] == "succeeded", "Capture did not succeed"
    assert capture["url"] == expected_document["url"], "Capture URL does not match the checked-in proof"
    assert capture["referrer"] == expected_source["source_page_url"], (
        "Capture referrer does not match the checked-in proof"
    )
    assert capture.get("completed_at"), "Capture acquisition timestamp is missing"
    assert source.get("publisher") == expected_source["publisher"], (
        "Source publisher does not match the checked-in proof"
    )
    assert source.get("source_page_url") == expected_source["source_page_url"], (
        "Source page does not match the checked-in proof"
    )
    assert asset["media_type"] == "application/pdf", "Asset media type is not PDF"
    assert asset["sha256"] == document["asset_sha256"], "Document and provenance Asset hashes differ"

    asset_path, _asset_relative_path = _contained_path(
        Path(raw_dir), asset["storage_path"], label="Asset path"
    )
    observed_sha256, observed_asset_size = _stream_sha256(
        asset_path,
        maximum_bytes=MAX_ASSET_BYTES,
        label="Asset",
        expected_size=asset["byte_size"],
    )
    assert observed_sha256 == asset["sha256"], "Asset SHA-256 does not match immutable provenance"

    page = repository.get_page(expected_page_id)
    assert page is not None, f"Unknown expected Page: {expected_page_id}"
    assert page["id"] == expected_page_id, "Verifier resolved the wrong expected Page"
    assert page["case_id"] == case_id, "Expected Page does not belong to the Case"
    assert page["document_id"] == expected_document_id, "Expected Page does not belong to the expected Document"
    assert page["page_number"] == manifest["research_fixture"]["expected_page_number"] == 1, (
        "Expected citation must resolve to page 1"
    )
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
    artifact_receipt = _verify_artifacts(
        page=page,
        selected_run=selected_run,
        derived_dir=Path(derived_dir),
    )
    artifact_text = artifact_receipt["decoded_text"]
    assert page.get("ocr_text") == artifact_text, "Page OCR text does not match selected text.txt"
    assert page.get("text") == artifact_text, "Searchable Page text does not match selected text.txt"

    run_configuration = selected_run.get("configuration") or {}
    receipt_profile = artifact_receipt.get("ocr_profile")
    assert isinstance(receipt_profile, dict), "OCR artifact receipt profile is missing"
    expected_configuration = {
        "profile_hash": artifact_receipt.get("profile_hash"),
        **receipt_profile,
    }
    assert run_configuration == expected_configuration, (
        "Selected ProcessingRun OCR profile does not match receipt.json"
    )
    assert artifact_receipt.get("engine") == selected_run.get("tool"), (
        "OCR artifact engine does not match the selected ProcessingRun"
    )
    assert artifact_receipt.get("engine_version") == selected_run.get("version"), (
        "OCR artifact engine version does not match the selected ProcessingRun"
    )
    receipt_warnings = artifact_receipt.get("warnings")
    assert isinstance(receipt_warnings, list), "OCR artifact receipt warnings are missing"
    assert receipt_warnings == (selected_run.get("warnings") or []), (
        "OCR artifact warnings do not match the selected ProcessingRun"
    )
    assert receipt_warnings == (page.get("warning_codes") or []), (
        "OCR artifact warnings do not match the Page warnings"
    )
    receipt_metrics = artifact_receipt.get("metrics")
    run_metrics = selected_run.get("metrics") or {}
    assert isinstance(receipt_metrics, dict), "OCR artifact receipt metrics are missing"
    for metric in ("word_count", "alphanumeric_characters"):
        assert receipt_metrics.get(metric) == run_metrics.get(metric), (
            f"OCR artifact metrics {metric} does not match the selected ProcessingRun"
        )
    receipt_confidence = _stored_confidence(
        receipt_metrics.get("confidence"), label="OCR artifact confidence"
    )
    run_confidence = _stored_confidence(
        run_metrics.get("confidence"), label="Selected ProcessingRun confidence"
    )
    page_confidence = _stored_confidence(page.get("ocr_confidence"), label="Page confidence")
    assert receipt_confidence == run_confidence == page_confidence, (
        "OCR confidence does not reconcile at stored one-decimal precision"
    )
    minimum_confidence = _stored_confidence(
        receipt_profile.get("min_confidence"), label="OCR profile minimum confidence"
    )
    assert page_confidence >= minimum_confidence, (
        "Searchable Page is below the configured minimum confidence"
    )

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
    assert search_match.get("text") == artifact_text.strip()[:1200], (
        "The approved search result text is not the deterministic selected Page projection"
    )
    assert _stored_confidence(
        search_match.get("ocr_confidence"), label="Search result confidence"
    ) == page_confidence, "Search result confidence does not match the Page"
    assert (search_match.get("warning_codes") or []) == (page.get("warning_codes") or []), (
        "Search result warnings do not match the Page"
    )

    quarantined_page_ids = [
        item["id"] for item in document_pages if item.get("quality_status") == "ocr_quarantined"
    ]
    assert len(quarantined_page_ids) == coverage["quarantined_ocr_pages"], (
        "Bounded Document Pages do not reconcile to quarantined coverage"
    )
    for quarantined_page_id in quarantined_page_ids:
        quarantined_page = repository.get_page(quarantined_page_id)
        assert quarantined_page is not None, "OCR-quarantined Page is not explicitly retrievable"
        assert quarantined_page.get("quality_status") == "ocr_quarantined", (
            "Explicitly retrieved quarantined Page has the wrong status"
        )
        probe = _quarantine_probe(quarantined_page.get("ocr_text") or "")
        exact_page_ids = _source_page_ids(
            repository.search_exact(case_id=case_id, phrase=probe, limit=10)
        )
        ordinary_page_ids = _source_page_ids(
            repository.search(case_id=case_id, query=probe, limit=10)
        )
        assert quarantined_page_id not in exact_page_ids, (
            "An OCR-quarantined Page leaked into exact search"
        )
        assert quarantined_page_id not in ordinary_page_ids, (
            "An OCR-quarantined Page leaked into ordinary search"
        )

    finding_file, finding_relative_path = _contained_path(
        Path(findings_dir), finding_path, label="Finding path"
    )
    finding_markdown = _read_bounded_text(
        finding_file,
        maximum_bytes=MAX_FINDING_BYTES,
        label="Finding",
    )
    front_matter, assessment, coverage_limitations = _parse_finding(finding_markdown)
    assert front_matter.get("case") == case_id, "Finding Case does not match the proof Case"
    assert front_matter.get("research_question") == expected_question, (
        "Finding research question does not match the checked-in proof"
    )
    expected_citation = {
        "page_id": expected_page_id,
        "document_id": expected_document_id,
        "page_number": 1,
        "asset_sha256": observed_sha256,
    }
    citations = front_matter.get("citations") or []
    assert any(
        all(citation.get(key) == value for key, value in expected_citation.items())
        for citation in citations
    ), "Finding citation does not bind the expected Page, Document, and Asset"
    normalized_assessment = " ".join(assessment.lower().split())
    assert all(term in normalized_assessment for term in ANSWER_TERMS), (
        "Finding answer substance does not contain the approved NARA answer"
    )
    assert coverage_limitations.strip(), "Finding coverage limitations are empty"
    expected_coverage_statement = _expected_coverage_statement(coverage)
    assert " ".join(coverage_limitations.split()) == expected_coverage_statement, (
        "Finding coverage statement does not match the reconciled verification scope"
    )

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
            "byte_size": observed_asset_size,
            "media_type": asset["media_type"],
        },
        "coverage": {
            key: coverage[key]
            for key in ("known_pages", "searchable_pages", *COVERAGE_CATEGORIES)
        },
        "page": {
            "page_number": page["page_number"],
            "quality_status": page["quality_status"],
            "text_source": page["search_text_source"],
            "ocr_confidence": page["ocr_confidence"],
            "artifact_path": page["ocr_artifact_path"],
            "artifact_receipt_sha256": artifact_receipt["receipt_sha256"],
            "artifact_text_sha256": artifact_receipt["text_sha256"],
            "artifact_tsv_sha256": artifact_receipt["tsv_sha256"],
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
        "quarantine_checks": {"checked_pages": len(quarantined_page_ids)},
        "jobs": {
            key: ocr_jobs.get(key, 0)
            for key in ("queued", "leased", "retrying", "failed", "succeeded")
        },
        "finding_path": finding_relative_path,
        "timestamp": timestamp,
    }


def _bounded_json(path: Path) -> dict:
    assert path.is_file(), "Verifier input JSON is missing"
    payload = _read_bounded_bytes(path, maximum_bytes=MAX_INPUT_BYTES, label="Verifier input JSON")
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
    derived_dir=None,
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
            derived_dir = settings.derived_dir
            findings_dir = settings.findings_dir
        receipt = verify_case(
            repository,
            values["case_id"],
            expected_document_id=values["document_id"],
            expected_page_id=values["page_id"],
            finding_path=values["finding_path"],
            raw_dir=raw_dir,
            derived_dir=derived_dir,
            findings_dir=findings_dir,
            operations=operations,
            now=now,
        )
        exit_code = 0
    except AssertionError as error:
        receipt = {"passed": False, "error": str(error)[:1000]}
        exit_code = 1
    except Exception as error:
        receipt = {
            "passed": False,
            "error": f"Verification could not complete safely ({type(error).__name__})",
        }
        exit_code = 1
    print(json.dumps(receipt, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
