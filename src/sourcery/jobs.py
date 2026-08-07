from datetime import datetime, timedelta, timezone
from collections.abc import Collection

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from sourcery.ids import new_id
from sourcery.models import Capture, Case, Document, Job, Page, Source, SourceFeed, SourceScoutWatch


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
            return {**_job_dict(job), "created": inserted_id is not None}

    def enqueue_ocr_page(
        self,
        *,
        page_id: str,
        case_id: str,
        source_id: str | None,
        profile_hash: str,
        reason: str,
        priority: int = 20,
        force_request_id: str | None = None,
    ) -> dict:
        suffix = force_request_id or profile_hash
        idempotency_key = f"ocr:{page_id}:{suffix}"
        created_at = _utc()
        payload = {"page_id": page_id, "profile_hash": profile_hash, "reason": reason}
        with self.database.session() as session:
            inserted_id = session.scalar(
                insert(Job)
                .values(
                    id=new_id("job"),
                    case_id=case_id,
                    source_id=source_id,
                    kind="ocr_page",
                    idempotency_key=idempotency_key,
                    payload=payload,
                    priority=priority,
                    max_attempts=3,
                    available_at=created_at,
                    created_at=created_at,
                    updated_at=created_at,
                )
                .on_conflict_do_nothing(index_elements=[Job.idempotency_key])
                .returning(Job.id)
            )
            job = session.get(Job, inserted_id) if inserted_id else session.scalar(
                select(Job).where(Job.idempotency_key == idempotency_key).with_for_update()
            )
            if (
                inserted_id is None
                and force_request_id is None
                and job.state in {"queued", "leased"}
                and priority > job.priority
            ):
                job.priority = priority
                job.payload = {**job.payload, "reason": reason}
                job.updated_at = created_at
            session.flush()
            return {**_job_dict(job), "created": inserted_id is not None}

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

    def get_feed(self, feed_id: str) -> dict | None:
        with self.database.session() as session:
            row = session.execute(
                select(SourceFeed, Source)
                .join(Source, Source.id == SourceFeed.source_id)
                .where(SourceFeed.id == feed_id)
            ).one_or_none()
            if row is None:
                return None
            feed, source = row
            return {
                **_feed_dict(feed, created=False),
                "case_id": source.case_id,
            }

    def schedule_due_feeds(self, *, now: datetime | None = None) -> int:
        scheduled_at = _utc(now)
        created = 0
        with self.database.session() as session:
            rows = session.execute(
                select(SourceFeed, Source)
                .join(Source, Source.id == SourceFeed.source_id)
                .where(SourceFeed.enabled.is_(True), SourceFeed.next_poll_at <= scheduled_at)
                .order_by(SourceFeed.next_poll_at, SourceFeed.id)
                .with_for_update(of=SourceFeed, skip_locked=True)
            ).all()
            for feed, source in rows:
                slot = feed.next_poll_at
                inserted_id = session.scalar(
                    insert(Job)
                    .values(
                        id=new_id("job"),
                        case_id=source.case_id,
                        source_id=source.id,
                        kind=f"poll_{feed.connector}",
                        idempotency_key=f"poll:{feed.id}:{slot.astimezone(timezone.utc).isoformat()}",
                        payload={"feed_id": feed.id},
                        priority=100,
                        max_attempts=4,
                        available_at=scheduled_at,
                        created_at=scheduled_at,
                        updated_at=scheduled_at,
                    )
                    .on_conflict_do_nothing(index_elements=[Job.idempotency_key])
                    .returning(Job.id)
                )
                created += int(inserted_id is not None)
                while feed.next_poll_at <= scheduled_at:
                    feed.next_poll_at += timedelta(seconds=feed.poll_interval_seconds)
                feed.updated_at = scheduled_at
        return created

    def schedule_due_scout_watches(self, *, now: datetime | None = None) -> int:
        scheduled_at = _utc(now)
        created = 0
        with self.database.session() as session:
            rows = session.scalars(
                select(SourceScoutWatch)
                .where(SourceScoutWatch.enabled.is_(True), SourceScoutWatch.next_poll_at <= scheduled_at)
                .order_by(SourceScoutWatch.next_poll_at, SourceScoutWatch.id)
                .with_for_update(skip_locked=True)
            ).all()
            for watch in rows:
                slot = watch.next_poll_at
                inserted_id = session.scalar(
                    insert(Job)
                    .values(
                        id=new_id("job"), case_id=None, source_id=None, kind=f"scout_{watch.connector}",
                        idempotency_key=f"scout:{watch.id}:{slot.astimezone(timezone.utc).isoformat()}",
                        payload={"watch_id": watch.id}, priority=110, max_attempts=4,
                        available_at=scheduled_at, created_at=scheduled_at, updated_at=scheduled_at,
                    )
                    .on_conflict_do_nothing(index_elements=[Job.idempotency_key])
                    .returning(Job.id)
                )
                created += int(inserted_id is not None)
                while watch.next_poll_at <= scheduled_at:
                    watch.next_poll_at += timedelta(seconds=watch.poll_interval_seconds)
                watch.updated_at = scheduled_at
        return created

    def enqueue_many(self, jobs: list[dict], *, now: datetime | None = None) -> int:
        created_at = _utc(now)
        created = 0
        with self.database.session() as session:
            for item in jobs:
                inserted_id = session.scalar(
                    insert(Job)
                    .values(
                        id=new_id("job"),
                        case_id=item.get("case_id"),
                        source_id=item.get("source_id"),
                        kind=item["kind"],
                        idempotency_key=item["idempotency_key"],
                        payload=item["payload"],
                        priority=item.get("priority", 0),
                        max_attempts=item.get("max_attempts", 3),
                        available_at=item.get("available_at", created_at),
                        created_at=created_at,
                        updated_at=created_at,
                    )
                    .on_conflict_do_nothing(index_elements=[Job.idempotency_key])
                    .returning(Job.id)
                )
                created += int(inserted_id is not None)
        return created

    def record_feed_poll(
        self,
        feed_id: str,
        *,
        error: str | None = None,
        now: datetime | None = None,
    ) -> dict:
        polled_at = _utc(now)
        with self.database.session() as session:
            feed = session.get(SourceFeed, feed_id)
            if feed is None:
                raise KeyError(f"Unknown feed: {feed_id}")
            feed.last_polled_at = polled_at
            feed.last_error = error[:8000] if error else None
            if error is None:
                feed.last_succeeded_at = polled_at
            feed.updated_at = polled_at
            session.flush()
            return _feed_dict(feed, created=False)

    def get_case_pulse(self, case_id: str, *, now: datetime | None = None) -> dict | None:
        generated_at = _utc(now)
        with self.database.session() as session:
            case = session.get(Case, case_id)
            if case is None:
                return None
            state_counts = dict(
                session.execute(
                    select(Job.state, func.count()).where(Job.case_id == case_id).group_by(Job.state)
                ).all()
            )
            expired_leases = session.scalar(
                select(func.count())
                .select_from(Job)
                .where(Job.case_id == case_id, Job.state == "leased", Job.leased_until < generated_at)
            )
            waiting_to_retry = session.scalar(
                select(func.count())
                .select_from(Job)
                .where(Job.case_id == case_id, Job.state == "queued", Job.attempts > 0)
            )
            feed_rows = session.scalars(
                select(SourceFeed)
                .join(Source, Source.id == SourceFeed.source_id)
                .where(Source.case_id == case_id)
                .order_by(SourceFeed.created_at)
                .limit(10)
            ).all()
            failed_jobs = session.scalars(
                select(Job)
                .where(Job.case_id == case_id, Job.state == "failed")
                .order_by(Job.completed_at.desc(), Job.updated_at.desc())
                .limit(10)
            ).all()
            known_documents = session.scalar(
                select(func.count()).select_from(Document).where(Document.case_id == case_id)
            )
            processed_documents = session.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.case_id == case_id, Document.status == "processed")
            )
            known_pages = session.scalar(
                select(func.count()).select_from(Page).join(Document).where(Document.case_id == case_id)
            )
            searchable_pages = session.scalar(
                select(func.count())
                .select_from(Page)
                .join(Document)
                .where(
                    Document.case_id == case_id,
                    Page.quality_status.in_(("native_searchable", "ocr_searchable")),
                )
            )
            page_state_counts = dict(
                session.execute(
                    select(Page.quality_status, func.count())
                    .join(Document)
                    .where(Document.case_id == case_id)
                    .group_by(Page.quality_status)
                ).all()
            )
            categories = {
                "unclassified_pages": page_state_counts.get("unclassified", 0),
                "native_searchable_pages": page_state_counts.get("native_searchable", 0),
                "ocr_searchable_pages": page_state_counts.get("ocr_searchable", 0),
                "pending_ocr_pages": page_state_counts.get("ocr_pending", 0),
                "quarantined_ocr_pages": page_state_counts.get("ocr_quarantined", 0),
                "failed_ocr_pages": page_state_counts.get("ocr_failed", 0),
                "blank_pages": page_state_counts.get("blank", 0),
            }
            ocr_state_counts = dict(
                session.execute(
                    select(Job.state, func.count())
                    .where(Job.case_id == case_id, Job.kind == "ocr_page")
                    .group_by(Job.state)
                ).all()
            )
            oldest_ocr_pending = session.scalar(
                select(func.min(Job.created_at)).where(
                    Job.case_id == case_id,
                    Job.kind == "ocr_page",
                    Job.state == "queued",
                )
            )
            ocr_succeeded_last_hour = session.scalar(
                select(func.count()).select_from(Job).where(
                    Job.case_id == case_id,
                    Job.kind == "ocr_page",
                    Job.state == "succeeded",
                    Job.completed_at >= generated_at - timedelta(hours=1),
                    Job.completed_at <= generated_at,
                )
            )
            failed_captures = session.scalar(
                select(func.count())
                .select_from(Capture)
                .where(Capture.case_id == case_id, Capture.outcome == "failed")
            )
            incomplete_captures = session.scalar(
                select(func.count())
                .select_from(Capture)
                .where(Capture.case_id == case_id, Capture.outcome == "started")
            )
            quarantined_documents = session.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.case_id == case_id, Document.status == "quarantined")
            )
            unsearchable_pages = known_pages - searchable_pages
            jobs = {
                "queued": state_counts.get("queued", 0),
                "leased": state_counts.get("leased", 0),
                "succeeded": state_counts.get("succeeded", 0),
                "failed": state_counts.get("failed", 0),
                "expired_leases": expired_leases,
                "waiting_to_retry": waiting_to_retry,
            }
            ocr_jobs = {
                "queued": ocr_state_counts.get("queued", 0),
                "leased": ocr_state_counts.get("leased", 0),
                "retrying": session.scalar(
                    select(func.count()).select_from(Job).where(
                        Job.case_id == case_id,
                        Job.kind == "ocr_page",
                        Job.state == "queued",
                        Job.attempts > 0,
                    )
                ),
                "failed": ocr_state_counts.get("failed", 0),
                "succeeded": ocr_state_counts.get("succeeded", 0),
                "oldest_pending_age_seconds": (
                    max(0.0, (generated_at - oldest_ocr_pending).total_seconds())
                    if oldest_ocr_pending is not None else None
                ),
                "succeeded_last_hour": ocr_succeeded_last_hour,
                "quarantined_pages": categories["quarantined_ocr_pages"],
            }
            coverage = {
                "known_documents": known_documents,
                "acquired_documents": known_documents,
                "processed_documents": processed_documents,
                "known_pages": known_pages,
                "searchable_pages": searchable_pages,
                "unsearchable_pages": unsearchable_pages,
                "failed_captures": failed_captures,
                "incomplete_captures": incomplete_captures,
                "quarantined_documents": quarantined_documents,
                "searchable_percent": round((searchable_pages / known_pages * 100), 1) if known_pages else 0.0,
                **categories,
            }
            reasons = []
            if jobs["failed"]:
                reasons.append(_count_phrase(jobs["failed"], "job terminally failed", "jobs terminally failed"))
            if expired_leases:
                reasons.append(_count_phrase(expired_leases, "job lease expired and awaits recovery", "job leases expired and await recovery"))
            if waiting_to_retry:
                reasons.append(_count_phrase(waiting_to_retry, "job is waiting to retry", "jobs are waiting to retry"))
            if failed_captures:
                reasons.append(_count_phrase(failed_captures, "capture failed", "captures failed"))
            if incomplete_captures:
                reasons.append(
                    _count_phrase(incomplete_captures, "capture is incomplete", "captures are incomplete")
                )
            if quarantined_documents:
                reasons.append(_count_phrase(quarantined_documents, "document is quarantined", "documents are quarantined"))
            if categories["pending_ocr_pages"]:
                reasons.append(_count_phrase(categories["pending_ocr_pages"], "page is pending OCR", "pages are pending OCR"))
            if categories["quarantined_ocr_pages"]:
                reasons.append(_count_phrase(categories["quarantined_ocr_pages"], "page has quarantined OCR", "pages have quarantined OCR"))
            if categories["failed_ocr_pages"]:
                reasons.append(_count_phrase(categories["failed_ocr_pages"], "page failed OCR", "pages failed OCR"))
            if categories["unclassified_pages"]:
                reasons.append(_count_phrase(categories["unclassified_pages"], "page is unclassified", "pages are unclassified"))
            qualification = (
                f"Search covers {searchable_pages} of {known_pages} known pages; "
                f"{unsearchable_pages} pages are currently outside search."
            )
            if unsearchable_pages:
                qualification += (
                    f" {categories['pending_ocr_pages']} pending OCR pages, "
                    f"{categories['quarantined_ocr_pages']} quarantined OCR pages, "
                    f"{categories['failed_ocr_pages']} failed OCR pages, "
                    f"{categories['unclassified_pages']} unclassified pages, and "
                    f"{categories['blank_pages']} blank "
                    f"{'page is' if categories['blank_pages'] == 1 else 'pages are'} intentionally outside search."
                )
            return {
                "case_id": case.id,
                "case_name": case.name,
                "generated_at": _iso(generated_at),
                "feeds": [
                    {
                        "feed_id": feed.id,
                        "connector": feed.connector,
                        "enabled": feed.enabled,
                        "next_poll_at": _iso(feed.next_poll_at),
                        "last_polled_at": _iso(feed.last_polled_at),
                        "last_succeeded_at": _iso(feed.last_succeeded_at),
                        "last_error": feed.last_error,
                    }
                    for feed in feed_rows
                ],
                "jobs": jobs,
                "ocr_jobs": ocr_jobs,
                "coverage": coverage,
                "recent_failures": [
                    {
                        "job_id": job.id,
                        "kind": job.kind,
                        "attempts": job.attempts,
                        "last_error": job.last_error,
                        "completed_at": _iso(job.completed_at),
                    }
                    for job in failed_jobs
                ],
                "attention_required": bool(reasons),
                "attention_reasons": reasons,
                "coverage_qualification": qualification,
            }

    def claim(
        self,
        *,
        worker_id: str,
        lease_seconds: int,
        now: datetime | None = None,
        kinds: Collection[str] | None = None,
    ) -> dict | None:
        claimed_at = _utc(now)
        claimed_kinds = tuple(dict.fromkeys(kinds)) if kinds is not None else None
        if claimed_kinds == ():
            return None
        with self.database.session() as session:
            expired_filters = [
                Job.state == "leased",
                Job.leased_until < claimed_at,
                Job.attempts >= Job.max_attempts,
            ]
            candidate_filters = [
                Job.attempts < Job.max_attempts,
                or_(
                    and_(Job.state == "queued", Job.available_at <= claimed_at),
                    and_(Job.state == "leased", Job.leased_until < claimed_at),
                ),
            ]
            if claimed_kinds is not None:
                expired_filters.append(Job.kind.in_(claimed_kinds))
                candidate_filters.append(Job.kind.in_(claimed_kinds))
            session.execute(
                update(Job)
                .where(*expired_filters)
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
                .where(*candidate_filters)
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


def _count_phrase(count: int, singular: str, plural: str) -> str:
    return f"{count} {singular if count == 1 else plural}."
