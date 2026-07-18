from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from sourcery.ids import new_id
from sourcery.models import Job, SourceFeed


class LeaseLost(RuntimeError):
    pass


def _utc(value: datetime | None = None) -> datetime:
    return value or datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat() if value else None


def _job_dict(job: Job) -> dict:
    return {
        "id": job.id,
        "case_id": job.case_id,
        "source_id": job.source_id,
        "kind": job.kind,
        "idempotency_key": job.idempotency_key,
        "payload": job.payload,
        "state": job.state,
        "priority": job.priority,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "available_at": _iso(job.available_at),
        "leased_at": _iso(job.leased_at),
        "leased_until": _iso(job.leased_until),
        "lease_owner": job.lease_owner,
        "last_error": job.last_error,
        "result": job.result,
        "completed_at": _iso(job.completed_at),
        "created_at": _iso(job.created_at),
        "updated_at": _iso(job.updated_at),
    }


def _feed_dict(feed: SourceFeed, *, created: bool) -> dict:
    return {
        "feed_id": feed.id,
        "source_id": feed.source_id,
        "connector": feed.connector,
        "configuration": feed.configuration,
        "enabled": feed.enabled,
        "poll_interval_seconds": feed.poll_interval_seconds,
        "next_poll_at": _iso(feed.next_poll_at),
        "last_polled_at": _iso(feed.last_polled_at),
        "last_succeeded_at": _iso(feed.last_succeeded_at),
        "last_error": feed.last_error,
        "created": created,
    }


class JobQueue:
    def __init__(self, database):
        self.database = database

    def enqueue(
        self,
        *,
        kind: str,
        case_id: str | None,
        source_id: str | None,
        idempotency_key: str,
        payload: dict,
        priority: int = 0,
        max_attempts: int = 3,
        available_at: datetime | None = None,
        now: datetime | None = None,
    ) -> dict:
        created_at = _utc(now)
        available_at = available_at or created_at
        with self.database.session() as session:
            inserted_id = session.scalar(
                insert(Job)
                .values(
                    id=new_id("job"),
                    case_id=case_id,
                    source_id=source_id,
                    kind=kind,
                    idempotency_key=idempotency_key,
                    payload=payload,
                    priority=priority,
                    max_attempts=max_attempts,
                    available_at=available_at,
                    created_at=created_at,
                    updated_at=created_at,
                )
                .on_conflict_do_nothing(index_elements=[Job.idempotency_key])
                .returning(Job.id)
            )
            job = session.get(Job, inserted_id) if inserted_id else session.scalar(
                select(Job).where(Job.idempotency_key == idempotency_key)
            )
            return _job_dict(job)

    def configure_feed(
        self,
        *,
        source_id: str,
        connector: str,
        configuration: dict,
        poll_interval_seconds: int,
        now: datetime | None = None,
    ) -> dict:
        configured_at = _utc(now)
        with self.database.session() as session:
            existing = session.scalar(select(SourceFeed).where(SourceFeed.source_id == source_id))
            if existing is not None:
                expected = (connector, configuration, poll_interval_seconds)
                observed = (existing.connector, existing.configuration, existing.poll_interval_seconds)
                if observed != expected:
                    raise ValueError("Existing feed configuration differs; approved source scope cannot change implicitly")
                return _feed_dict(existing, created=False)
            feed = SourceFeed(
                id=new_id("feed"),
                source_id=source_id,
                connector=connector,
                configuration=configuration,
                poll_interval_seconds=poll_interval_seconds,
                next_poll_at=configured_at,
                created_at=configured_at,
                updated_at=configured_at,
            )
            session.add(feed)
            session.flush()
            return _feed_dict(feed, created=True)

    def claim(self, *, worker_id: str, lease_seconds: int, now: datetime | None = None) -> dict | None:
        claimed_at = _utc(now)
        with self.database.session() as session:
            session.execute(
                update(Job)
                .where(
                    Job.state == "leased",
                    Job.leased_until < claimed_at,
                    Job.attempts >= Job.max_attempts,
                )
                .values(
                    state="failed",
                    last_error="Job lease expired after the final allowed attempt",
                    lease_owner=None,
                    leased_at=None,
                    leased_until=None,
                    completed_at=claimed_at,
                    updated_at=claimed_at,
                )
            )
            candidate = session.scalar(
                select(Job)
                .where(
                    Job.attempts < Job.max_attempts,
                    or_(
                        and_(Job.state == "queued", Job.available_at <= claimed_at),
                        and_(Job.state == "leased", Job.leased_until < claimed_at),
                    ),
                )
                .order_by(Job.priority.desc(), Job.available_at, Job.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if candidate is None:
                return None
            candidate.state = "leased"
            candidate.attempts += 1
            candidate.lease_owner = worker_id
            candidate.leased_at = claimed_at
            candidate.leased_until = claimed_at + timedelta(seconds=lease_seconds)
            candidate.updated_at = claimed_at
            session.flush()
            return _job_dict(candidate)

    def succeed(
        self,
        job_id: str,
        *,
        worker_id: str,
        result: dict,
        now: datetime | None = None,
    ) -> dict:
        completed_at = _utc(now)
        with self.database.session() as session:
            job = self._owned_job(session, job_id, worker_id)
            job.state = "succeeded"
            job.result = result
            job.last_error = None
            job.lease_owner = None
            job.leased_at = None
            job.leased_until = None
            job.completed_at = completed_at
            job.updated_at = completed_at
            session.flush()
            return _job_dict(job)

    def fail(
        self,
        job_id: str,
        *,
        worker_id: str,
        error: str,
        now: datetime | None = None,
    ) -> dict:
        failed_at = _utc(now)
        with self.database.session() as session:
            job = self._owned_job(session, job_id, worker_id)
            job.last_error = error[:8000]
            job.lease_owner = None
            job.leased_at = None
            job.leased_until = None
            if job.attempts >= job.max_attempts:
                job.state = "failed"
                job.completed_at = failed_at
            else:
                backoff_seconds = min(60 * (2 ** (job.attempts - 1)), 3600)
                job.state = "queued"
                job.available_at = failed_at + timedelta(seconds=backoff_seconds)
                job.completed_at = None
            job.updated_at = failed_at
            session.flush()
            return _job_dict(job)

    @staticmethod
    def _owned_job(session, job_id: str, worker_id: str) -> Job:
        job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
        if job is None:
            raise KeyError(f"Unknown job: {job_id}")
        if job.state != "leased" or job.lease_owner != worker_id:
            raise LeaseLost(f"{worker_id} does not own the active lease for {job_id}")
        return job
