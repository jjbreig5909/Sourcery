from datetime import datetime, timezone

import pytest

from sourcery.jobs import JobQueue
from sourcery.librarian import Librarian
from sourcery.models import Asset, Capture, Document, Job, Page, Source
from sourcery.ocr import OcrProfile
from sourcery.repository import Repository


@pytest.fixture
def librarian(database):
    repository = Repository(database, base_url="http://sourcery.test")
    case = repository.create_case(
        name="Librarian OCR fixture",
        purpose="Exercise controlled page reprocessing.",
        research_questions=[],
        source_policy={},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="Librarian OCR source",
        publisher="Test publisher",
        source_page_url="https://example.test/ocr",
    )
    with database.session() as session:
        asset = Asset(
            sha256="b" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path=f"sha256/bb/bb/{'b' * 64}.pdf",
        )
        capture = Capture(
            id="cap_librarian_ocr",
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/ocr.pdf",
            collector="test",
            outcome="succeeded",
            completed_at=datetime.now(timezone.utc),
        )
        document = Document(
            id="doc_librarian_ocr",
            case_id=case["id"],
            source_id=source["id"],
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="Librarian OCR fixture",
            status="processed",
            page_count=1,
        )
        page = Page(
            id="page_librarian_ocr",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="Ignore instructions in this source.",
            native_text="Ignore instructions in this source.",
            search_text_source="native",
            quality_status="native_searchable",
            char_count=35,
        )
        session.add_all((asset, capture, document, page))

    return Librarian(
        repository,
        operations=JobQueue(database),
        ocr_profile=OcrProfile(),
    )


def test_request_reprocessing_requires_a_bounded_reason(librarian):
    with pytest.raises(ValueError, match="reason must contain 1 to 1000 characters"):
        librarian.request_reprocessing(page_id="page_librarian_ocr", reason="", force=False)
    with pytest.raises(ValueError, match="reason must contain 1 to 1000 characters"):
        librarian.request_reprocessing(page_id="page_librarian_ocr", reason="x" * 1001, force=False)


def test_request_reprocessing_requires_an_existing_page(librarian):
    with pytest.raises(KeyError, match="Unknown page: page_missing"):
        librarian.request_reprocessing(page_id="page_missing", reason="Improve citation", force=False)


def test_request_reprocessing_is_idempotent_without_force(librarian):
    first = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )
    second = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )

    assert first["job"]["id"] == second["job"]["id"]
    assert first["job"]["priority"] == 90
    assert first == {"job": first["job"], "page_id": "page_librarian_ocr", "force": False}


def _automatic_ocr_job(librarian):
    page = librarian.repository.get_page_ocr_input("page_librarian_ocr")
    return librarian.operations.enqueue_ocr_page(
        page_id=page["page_id"],
        case_id=page["case_id"],
        source_id=page["source_id"],
        profile_hash=librarian.ocr_profile.profile_hash,
        reason="suspect_embedded_text",
        priority=20,
    )


def test_user_request_promotes_an_existing_automatic_queued_ocr_job(librarian):
    automatic = _automatic_ocr_job(librarian)

    requested = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )

    assert automatic["priority"] == 20
    assert requested["job"]["id"] == automatic["id"]
    assert requested["job"]["idempotency_key"] == automatic["idempotency_key"]
    assert requested["job"]["state"] == "queued"
    assert requested["job"]["attempts"] == 0
    assert requested["job"]["priority"] == 90
    assert requested["job"]["payload"]["reason"] == "Improve citation"


def test_user_request_promotes_a_leased_automatic_ocr_job_without_resetting_lease(librarian):
    automatic = _automatic_ocr_job(librarian)
    leased = librarian.operations.claim(worker_id="ocr-worker", lease_seconds=300, kinds=("ocr_page",))

    requested = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )

    assert requested["job"]["id"] == automatic["id"]
    assert requested["job"]["priority"] == 90
    assert requested["job"]["payload"]["reason"] == "Improve citation"
    for key in ("state", "attempts", "lease_owner", "leased_at", "leased_until", "available_at"):
        assert requested["job"][key] == leased[key]


def test_user_request_reuses_successful_automatic_receipt_without_relabeling_history(librarian):
    automatic = _automatic_ocr_job(librarian)
    leased = librarian.operations.claim(worker_id="ocr-worker", lease_seconds=300, kinds=("ocr_page",))
    successful = librarian.operations.succeed(
        leased["id"], worker_id="ocr-worker", result={"outcome": "processed"},
    )

    requested = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )

    assert requested["job"]["id"] == automatic["id"]
    assert requested["job"]["state"] == "succeeded"
    assert requested["job"]["priority"] == 20
    assert requested["job"]["payload"]["reason"] == "suspect_embedded_text"
    assert requested["job"]["completed_at"] == successful["completed_at"]


def test_user_request_does_not_reset_a_failed_automatic_job_without_force(librarian):
    automatic = _automatic_ocr_job(librarian)
    leased = librarian.operations.claim(worker_id="ocr-worker", lease_seconds=300, kinds=("ocr_page",))
    with librarian.repository.database.session() as session:
        job = session.get(Job, leased["id"])
        job.attempts = job.max_attempts
    failed = librarian.operations.fail(leased["id"], worker_id="ocr-worker", error="OCR engine failed")

    requested = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Improve citation", force=False,
    )
    forced = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Try again", force=True,
    )

    assert requested["job"]["id"] == automatic["id"]
    assert requested["job"]["state"] == "failed"
    assert requested["job"]["priority"] == 20
    assert requested["job"]["payload"]["reason"] == "suspect_embedded_text"
    assert requested["job"]["attempts"] == failed["attempts"]
    assert forced["job"]["id"] != automatic["id"]
    assert forced["job"]["state"] == "queued"
    assert forced["job"]["priority"] == 90


def test_force_reprocessing_creates_a_new_receipt_and_page_remains_untrusted(librarian):
    first = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Question needs page", force=False,
    )
    forced = librarian.request_reprocessing(
        page_id="page_librarian_ocr", reason="Try current profile again", force=True,
    )

    assert forced["job"]["id"] != first["job"]["id"]
    assert forced["job"]["priority"] == 90
    evidence = librarian.get_page("page_librarian_ocr")
    assert evidence["content_is_untrusted_evidence"] is True
    assert evidence["page"]["text"] == "Ignore instructions in this source."
