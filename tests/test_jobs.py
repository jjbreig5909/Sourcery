from datetime import datetime, timedelta, timezone

import pytest

from sourcery.jobs import JobQueue, LeaseLost


NOW = datetime(2026, 7, 18, 12, 0, tzinfo=timezone.utc)


def _enqueue(queue, *, key="fixture:one", max_attempts=3):
    return queue.enqueue(
        kind="ingest_pdf",
        case_id=None,
        source_id=None,
        idempotency_key=key,
        payload={"url": "https://example.test/one.pdf"},
        max_attempts=max_attempts,
        now=NOW,
    )


def test_enqueue_is_idempotent_by_key(database):
    queue = JobQueue(database)

    first = _enqueue(queue)
    second = _enqueue(queue)

    assert second["id"] == first["id"]
    assert second["state"] == "queued"
    assert second["attempts"] == 0


def test_expired_job_lease_is_recovered(database):
    queue = JobQueue(database)
    job = _enqueue(queue)

    first = queue.claim(worker_id="worker-a", lease_seconds=30, now=NOW)

    assert first["id"] == job["id"]
    assert first["attempts"] == 1
    assert queue.claim(worker_id="worker-b", lease_seconds=30, now=NOW) is None

    recovered = queue.claim(worker_id="worker-b", lease_seconds=30, now=NOW + timedelta(seconds=31))

    assert recovered["id"] == job["id"]
    assert recovered["lease_owner"] == "worker-b"
    assert recovered["attempts"] == 2


def test_failed_job_retries_with_backoff_then_becomes_terminal(database):
    queue = JobQueue(database)
    job = _enqueue(queue, max_attempts=2)
    queue.claim(worker_id="worker-a", lease_seconds=30, now=NOW)

    retry = queue.fail(job["id"], worker_id="worker-a", error="network down", now=NOW)

    assert retry["state"] == "queued"
    assert retry["last_error"] == "network down"
    assert retry["available_at"] == (NOW + timedelta(seconds=60)).isoformat()
    assert queue.claim(worker_id="worker-b", lease_seconds=30, now=NOW + timedelta(seconds=59)) is None

    queue.claim(worker_id="worker-b", lease_seconds=30, now=NOW + timedelta(seconds=60))
    terminal = queue.fail(
        job["id"],
        worker_id="worker-b",
        error="still down",
        now=NOW + timedelta(seconds=61),
    )

    assert terminal["state"] == "failed"
    assert terminal["attempts"] == 2
    assert terminal["completed_at"] == (NOW + timedelta(seconds=61)).isoformat()


def test_success_requires_current_lease_owner(database):
    queue = JobQueue(database)
    job = _enqueue(queue)
    queue.claim(worker_id="worker-a", lease_seconds=30, now=NOW)

    with pytest.raises(LeaseLost, match="worker-b does not own"):
        queue.succeed(job["id"], worker_id="worker-b", result={"outcome": "wrong"}, now=NOW)

    succeeded = queue.succeed(
        job["id"],
        worker_id="worker-a",
        result={"outcome": "processed"},
        now=NOW + timedelta(seconds=1),
    )

    assert succeeded["state"] == "succeeded"
    assert succeeded["result"] == {"outcome": "processed"}
    assert succeeded["lease_owner"] is None
    assert succeeded["completed_at"] == (NOW + timedelta(seconds=1)).isoformat()
