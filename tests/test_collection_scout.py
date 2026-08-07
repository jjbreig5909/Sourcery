from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import func, select

from sourcery.jobs import JobQueue
from sourcery.models import Case, CollectionProposal, Job, Source, SourceFeed
from sourcery.repository import Repository
from sourcery.scout import CollectionScoutService
from sourcery.worker import Worker


WATCH_PATH = Path("cases/federal-register-presidential-documents-2025/scout.json")
NOW = datetime(2026, 8, 7, 12, 0, tzinfo=timezone.utc)


def _document():
    return {
        "external_id": "2025-99999", "title": "Presidential documents fixture", "source_date": "2025-02-03",
        "url": "https://www.govinfo.gov/content/pkg/FR-2025-02-03/pdf/2025-99999.pdf",
        "referrer": "https://www.federalregister.gov/documents/2025/02/03/2025-99999/fixture",
    }


class Connector:
    def __init__(self): self.calls = []
    def discover(self, configuration):
        self.calls.append(configuration)
        return SimpleNamespace(reported_count=1, request_urls=("https://www.federalregister.gov/api/v1/documents.json",), documents=(_document(),))


def _service(database):
    return CollectionScoutService(database, Repository(database))


def test_due_scout_slot_is_idempotent_and_metadata_only(database):
    service = _service(database)
    watch = service.configure_watch(WATCH_PATH, now=NOW)
    queue = JobQueue(database)

    assert queue.schedule_due_scout_watches(now=NOW) == 1
    assert queue.schedule_due_scout_watches(now=NOW) == 0
    job = queue.claim(worker_id="worker", lease_seconds=30, now=NOW, kinds=("scout_federal_register",))
    assert job["kind"] == "scout_federal_register"
    assert job["payload"] == {"watch_id": watch["watch_id"]}
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(Case)) == 0
        assert session.scalar(select(func.count()).select_from(CollectionProposal)) == 0


def test_worker_scout_creates_only_a_pending_proposal_before_human_decision(database):
    service = _service(database)
    watch = service.configure_watch(WATCH_PATH, now=NOW)
    queue = JobQueue(database)
    connector = Connector()
    worker = Worker(
        queue=queue, repository=Repository(database), intake=None, extractor=None, connector=connector,
        scouts=service, worker_id="worker", lease_seconds=30,
    )

    completed = worker.run_once(now=NOW)

    assert completed["state"] == "succeeded"
    assert completed["result"]["proposal"]["state"] == "pending"
    assert connector.calls[0]["document_type"] == "PRESDOCU"
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(Case)) == 0
        assert session.scalar(select(func.count()).select_from(Source)) == 0
        assert session.scalar(select(func.count()).select_from(SourceFeed)) == 0
        assert session.scalar(select(func.count()).select_from(CollectionProposal)) == 1
    assert completed["result"]["watch_id"] == watch["watch_id"]


def test_acceptance_is_atomic_idempotent_and_rejection_never_materializes_a_case(database):
    service = _service(database)
    watch = service.configure_watch(WATCH_PATH, now=NOW)
    proposed = service.run_federal_register_watch(watch["watch_id"], connector=Connector(), now=NOW)["proposal"]

    rejected = service.decide_proposal(
        proposal_id=proposed["proposal_id"], outcome="rejected", reviewer="Jeff", decision_note="Not this collection.", now=NOW,
    )
    assert rejected["state"] == "rejected"
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(Case)) == 0

    assert service.get_proposal(proposed["proposal_id"])["case_id"] is None


def test_acceptance_materializes_one_feed_and_repeating_same_decision_is_safe(database):
    service = _service(database)
    watch = service.configure_watch(WATCH_PATH, now=NOW)
    proposal = service.run_federal_register_watch(watch["watch_id"], connector=Connector(), now=NOW)["proposal"]
    kwargs = {"proposal_id": proposal["proposal_id"], "outcome": "accepted", "reviewer": "Jeff", "decision_note": "Proceed with this bounded collection.", "now": NOW}

    first = service.decide_proposal(**kwargs)
    second = service.decide_proposal(**kwargs)

    assert first["state"] == second["state"] == "accepted"
    assert first["case_id"] == second["case_id"]
    with database.session() as session:
        assert session.scalar(select(func.count()).select_from(Case)) == 1
        assert session.scalar(select(func.count()).select_from(Source)) == 1
        assert session.scalar(select(func.count()).select_from(SourceFeed)) == 1
        feed = session.scalar(select(SourceFeed))
        assert feed.configuration["document_type"] == "PRESDOCU"
        assert feed.next_poll_at == NOW
