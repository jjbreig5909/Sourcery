import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import pytest

from sourcery.scout import (
    MAX_DISCOVERY_SAMPLE,
    build_collection_proposal,
    build_discovery_receipt,
    load_scout_watch,
    scout_watch_fingerprint,
)


WATCH_PATH = Path("cases/federal-register-presidential-documents-2025/scout.json")
OBSERVED_AT = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)


def _document(number=1, *, source_date="2025-02-03", pdf_host="www.govinfo.gov", referrer_host="www.federalregister.gov"):
    return {
        "external_id": f"2025-{number:05d}",
        "title": f"Presidential document {number}",
        "source_date": source_date,
        "url": f"https://{pdf_host}/content/pkg/FR-2025-02-03/pdf/2025-{number:05d}.pdf",
        "referrer": f"https://{referrer_host}/documents/2025/02/03/2025-{number:05d}/fixture",
    }


def test_checked_in_watch_is_a_later_bounded_presidential_documents_scope():
    watch = load_scout_watch(WATCH_PATH)

    assert watch["watch"]["connector"] == "federal_register"
    assert watch["watch"]["document_type"] == "PRESDOCU"
    assert watch["watch"]["publication_date_gte"] == "2025-02-01"
    assert watch["watch"]["publication_date_lte"] == "2025-02-15"
    assert watch["watch"]["max_documents"] == 250


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda value: value["watch"].update(api_url="http://www.federalregister.gov/api/v1/documents.json"), "HTTPS"),
        (lambda value: value["watch"].update(api_url="https://user@www.federalregister.gov/api/v1/documents.json"), "credentials"),
        (lambda value: value["watch"].update(api_url="https://www.federalregister.gov:443/api/v1/documents.json"), "explicit port"),
        (lambda value: value["watch"].update(api_url="https://www.federalregister.gov/api/v1/other.json"), "path"),
        (lambda value: value["watch"].update(pdf_hosts=["example.test"]), "GovInfo"),
        (lambda value: value["watch"].update(document_type="RULE"), "Presidential Documents"),
        (lambda value: value["watch"].update(publication_date_gte="2025-01-15"), "later than"),
        (lambda value: value["watch"].update(publication_date_lte="2026-01-01"), "within 2025"),
        (lambda value: value["watch"].update(max_documents=1001), "between 1 and 1000"),
        (lambda value: value["watch"].update(poll_interval_seconds=299), "at least 300"),
    ],
)
def test_watch_rejects_hostile_or_unbounded_scope(tmp_path, mutate, message):
    value = json.loads(WATCH_PATH.read_text(encoding="utf-8"))
    mutate(value)
    path = tmp_path / "scout.json"
    path.write_text(json.dumps(value), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_scout_watch(path)


def test_watch_fingerprint_is_canonical_and_excludes_rationale():
    watch = load_scout_watch(WATCH_PATH)
    equivalent = deepcopy(watch)
    equivalent["proposal"]["rationale"] = "Different reviewer-facing prose."

    assert scout_watch_fingerprint(watch) == scout_watch_fingerprint(equivalent)
    changed = deepcopy(watch)
    changed["watch"]["publication_date_lte"] = "2025-02-14"
    assert scout_watch_fingerprint(watch) != scout_watch_fingerprint(changed)


def test_metadata_receipt_is_capped_validated_and_contains_no_body_text():
    watch = load_scout_watch(WATCH_PATH)
    documents = [_document(number) for number in range(1, MAX_DISCOVERY_SAMPLE + 4)]

    receipt = build_discovery_receipt(
        watch,
        reported_count=20,
        request_urls=["https://www.federalregister.gov/api/v1/documents.json?page=1"],
        documents=documents,
        observed_at=OBSERVED_AT,
    )

    assert receipt["discovered_count"] == len(documents)
    assert len(receipt["sample"]) == MAX_DISCOVERY_SAMPLE
    assert set(receipt["sample"][0]) == {"external_id", "title", "source_date", "url", "referrer"}
    assert "text" not in json.dumps(receipt)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda document: document.update(url="https://example.test/file.pdf"), "PDF URL host"),
        (lambda document: document.update(referrer="https://example.test/document"), "HTML receipt URL host"),
        (lambda document: document.update(source_date="2025-01-15"), "outside the approved window"),
    ],
)
def test_metadata_receipt_fails_closed_on_hostile_discovery_metadata(mutate, message):
    watch = load_scout_watch(WATCH_PATH)
    document = _document()
    mutate(document)

    with pytest.raises(ValueError, match=message):
        build_discovery_receipt(
            watch,
            reported_count=1,
            request_urls=["https://www.federalregister.gov/api/v1/documents.json"],
            documents=[document],
            observed_at=OBSERVED_AT,
        )


def test_proposal_is_deterministic_pending_and_cannot_contain_intake_work():
    watch = load_scout_watch(WATCH_PATH)
    kwargs = {
        "reported_count": 1,
        "request_urls": ["https://www.federalregister.gov/api/v1/documents.json"],
        "documents": [_document()],
        "observed_at": OBSERVED_AT,
    }

    first = build_collection_proposal(watch, **kwargs)
    second = build_collection_proposal(watch, **kwargs)

    assert first == second
    assert first["state"] == "pending"
    assert first["feed_spec"]["document_type"] == "PRESDOCU"
    assert "intake" not in first
    assert "jobs" not in first
    assert "asset" not in json.dumps(first).lower()
