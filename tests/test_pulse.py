from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from sourcery.ids import new_id
from sourcery.jobs import JobQueue
from sourcery.librarian import Librarian
from sourcery.models import Asset, Capture, Document, Job, Page, SourceFeed
from sourcery.repository import Repository
from sourcery.web import create_app


NOW = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)


def _case_source(repository):
    case = repository.create_case(
        name="Pulse fixture",
        purpose="Report overnight truth.",
        research_questions=[],
        source_policy={"approved_hosts": ["example.test"]},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="Pulse source",
        publisher="Fixture publisher",
        source_page_url="https://example.test/",
    )
    return case, source


def _job(case_id, source_id, *, state, attempts=0, max_attempts=3, suffix, **times):
    return Job(
        id=new_id("job"),
        case_id=case_id,
        source_id=source_id,
        kind="ingest_pdf",
        idempotency_key=f"pulse:{suffix}",
        payload={"source_text": "must never appear in Pulse"},
        state=state,
        attempts=attempts,
        max_attempts=max_attempts,
        available_at=times.get("available_at", NOW),
        leased_at=times.get("leased_at"),
        leased_until=times.get("leased_until"),
        lease_owner=times.get("lease_owner"),
        last_error=times.get("last_error"),
        completed_at=times.get("completed_at"),
        created_at=NOW - timedelta(hours=1),
        updated_at=times.get("updated_at", NOW),
    )


def _populate_attention_state(database, case, source):
    with database.session() as session:
        session.add(SourceFeed(
            id=new_id("feed"),
            source_id=source["id"],
            connector="federal_register",
            configuration={"max_documents": 1000},
            poll_interval_seconds=86400,
            next_poll_at=NOW + timedelta(hours=12),
            last_polled_at=NOW - timedelta(minutes=10),
            last_succeeded_at=NOW - timedelta(minutes=10),
            created_at=NOW - timedelta(days=1),
            updated_at=NOW - timedelta(minutes=10),
        ))
        asset = Asset(
            sha256="a" * 64,
            byte_size=100,
            media_type="application/pdf",
            storage_path=f"sha256/aa/aa/{'a' * 64}.pdf",
            created_at=NOW - timedelta(hours=1),
        )
        session.add(asset)
        successful_capture = Capture(
            id=new_id("cap"),
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/processed.pdf",
            collector="fixture",
            outcome="succeeded",
            completed_at=NOW,
        )
        quarantined_capture = Capture(
            id=new_id("cap"),
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/quarantined.pdf",
            collector="fixture",
            outcome="succeeded",
            completed_at=NOW,
        )
        failed_capture = Capture(
            id=new_id("cap"),
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/failed.pdf",
            collector="fixture",
            outcome="failed",
            error="download failed",
            completed_at=NOW,
        )
        incomplete_capture = Capture(
            id=new_id("cap"),
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/interrupted.pdf",
            collector="fixture",
            outcome="started",
        )
        session.add_all([successful_capture, quarantined_capture, failed_capture, incomplete_capture])
        processed = Document(
            id=new_id("doc"),
            case_id=case["id"],
            source_id=source["id"],
            capture_id=successful_capture.id,
            asset_sha256=asset.sha256,
            title="Processed",
            status="processed",
            page_count=2,
            created_at=NOW,
        )
        quarantined = Document(
            id=new_id("doc"),
            case_id=case["id"],
            source_id=source["id"],
            capture_id=quarantined_capture.id,
            asset_sha256=asset.sha256,
            title="Quarantined",
            status="quarantined",
            created_at=NOW,
        )
        session.add_all([processed, quarantined])
        session.add_all([
            Page(
                id=new_id("page"),
                document_id=processed.id,
                page_number=1,
                source_label="1",
                text="Searchable evidence",
                native_text="Searchable evidence",
                search_text_source="native",
                quality_status="native_searchable",
                char_count=19,
            ),
            Page(
                id=new_id("page"),
                document_id=processed.id,
                page_number=2,
                source_label="2",
                text="",
                quality_status="unclassified",
                char_count=0,
            ),
        ])
        session.add_all([
            _job(case["id"], source["id"], state="queued", suffix="queued"),
            _job(
                case["id"],
                source["id"],
                state="queued",
                attempts=1,
                suffix="retry",
                available_at=NOW + timedelta(minutes=1),
                last_error="temporary failure",
            ),
            _job(
                case["id"],
                source["id"],
                state="leased",
                attempts=1,
                suffix="active",
                leased_at=NOW - timedelta(seconds=10),
                leased_until=NOW + timedelta(minutes=5),
                lease_owner="worker-active",
            ),
            _job(
                case["id"],
                source["id"],
                state="leased",
                attempts=1,
                suffix="expired",
                leased_at=NOW - timedelta(minutes=10),
                leased_until=NOW - timedelta(minutes=5),
                lease_owner="worker-dead",
            ),
            _job(
                case["id"],
                source["id"],
                state="succeeded",
                attempts=1,
                suffix="succeeded",
                completed_at=NOW - timedelta(minutes=2),
            ),
            _job(
                case["id"],
                source["id"],
                state="failed",
                attempts=3,
                max_attempts=3,
                suffix="failed",
                last_error="permanent failure",
                completed_at=NOW - timedelta(minutes=1),
            ),
        ])


def test_case_pulse_reports_attention_without_source_payloads(database):
    repository = Repository(database)
    queue = JobQueue(database)
    case, source = _case_source(repository)
    _populate_attention_state(database, case, source)

    pulse = queue.get_case_pulse(case["id"], now=NOW)

    assert pulse["jobs"] == {
        "queued": 2,
        "leased": 2,
        "succeeded": 1,
        "failed": 1,
        "expired_leases": 1,
        "waiting_to_retry": 1,
    }
    assert pulse["coverage"] == {
        "known_documents": 2,
        "acquired_documents": 2,
        "processed_documents": 1,
        "known_pages": 2,
        "searchable_pages": 1,
        "unsearchable_pages": 1,
        "failed_captures": 1,
        "incomplete_captures": 1,
        "quarantined_documents": 1,
        "searchable_percent": 50.0,
    }
    assert pulse["attention_required"] is True
    assert pulse["attention_reasons"] == [
        "1 job terminally failed.",
        "1 job lease expired and awaits recovery.",
        "1 job is waiting to retry.",
        "1 capture failed.",
        "1 capture is incomplete.",
        "1 document is quarantined.",
        "1 page is not searchable.",
    ]
    assert pulse["recent_failures"][0]["last_error"] == "permanent failure"
    assert "payload" not in pulse["recent_failures"][0]
    assert "source_text" not in str(pulse)
    assert pulse["feeds"][0]["connector"] == "federal_register"
    assert pulse["generated_at"] == NOW.isoformat()


def test_empty_case_pulse_is_clear(database):
    repository = Repository(database)
    case, _source = _case_source(repository)

    pulse = JobQueue(database).get_case_pulse(case["id"], now=NOW)

    assert pulse["attention_required"] is False
    assert pulse["attention_reasons"] == []
    assert pulse["coverage_qualification"].endswith("0 pages are currently outside search.")


def test_librarian_and_http_expose_same_bounded_pulse(database, tmp_path):
    repository = Repository(database)
    queue = JobQueue(database)
    case, source = _case_source(repository)
    _populate_attention_state(database, case, source)

    librarian_result = Librarian(repository, operations=queue).get_case_pulse(case["id"])
    response = TestClient(create_app(repository, raw_dir=tmp_path, operations=queue)).get(
        f"/api/cases/{case['id']}/pulse"
    )

    assert librarian_result["pulse"]["case_id"] == case["id"]
    assert response.status_code == 200
    assert response.json()["case_id"] == case["id"]
    assert len(response.json()["recent_failures"]) == 1


def test_http_pulse_returns_404_for_unknown_case(database, tmp_path):
    repository = Repository(database)
    response = TestClient(create_app(repository, raw_dir=tmp_path, operations=JobQueue(database))).get(
        "/api/cases/case_missing/pulse"
    )

    assert response.status_code == 404
