"""Focused M1 investigation-spine transactions and read projections."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import func, select, text, update

from sourcery.ids import new_id
from sourcery.models import (
    Case,
    CaseSection,
    Document,
    Finding,
    FindingContribution,
    Page,
    Resolution,
    Thread,
    ThreadCurrentRead,
    ThreadCurrentReadRef,
    ThreadRelation,
    ThreadStateChange,
    utcnow,
)


class InvestigationConflictError(RuntimeError):
    """A valid request cannot safely apply to the current durable state."""


class InvestigationNotFoundError(KeyError):
    """A requested M1 record does not exist."""


_UNSET = object()
_THREAD_STATES = {"active", "waiting", "resolved", "dead"}
_RELATION_TYPES = {
    "depends_on",
    "contradicts",
    "shares_evidence",
    "continuation_of",
    "contributes_to",
}


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat() if value else None


def _finding_sha256(finding: Finding) -> str:
    return sha256(finding.content.encode("utf-8")).hexdigest()


def _required_text(value, label: str, *, maximum: int = 4000) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{label} is required")
    if len(normalized) > maximum:
        raise ValueError(f"{label} must contain at most {maximum} characters")
    return normalized


def _optional_text(value, label: str, *, maximum: int = 4000) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    normalized = value.strip()
    if len(normalized) > maximum:
        raise ValueError(f"{label} must contain at most {maximum} characters")
    return normalized


def _title(value, label: str = "Title", *, allow_none: bool = False) -> str | None:
    if value is None and allow_none:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError(f"{label} is required")
    if len(normalized) > 300:
        raise ValueError(f"{label} must contain at most 300 characters")
    return normalized


def _bounded_order(value, label: str = "display_order") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def _bounded_limit(value, *, default: int, maximum: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("limit must be an integer")
    return min(max(value, 1), maximum)


class InvestigationService:
    """M1's relational service boundary; existing evidence remains in Repository."""

    def __init__(self, database, repository, *, operations=None):
        self.database = database
        self.repository = repository
        self.operations = operations

    # ------------------------------------------------------------------
    # Case and Section projections

    def list_cases(self, *, limit: int = 50) -> list[dict]:
        bounded = _bounded_limit(limit, default=50, maximum=50)
        with self.database.session() as session:
            cases = session.scalars(select(Case).order_by(Case.created_at.desc(), Case.id).limit(bounded)).all()
            return [self._case_dict(case) for case in cases]

    def get_case(self, case_id: str) -> dict:
        with self.database.session() as session:
            return self._case_dict(self._case(session, case_id))

    def get_case_by_slug(self, slug: str) -> dict | None:
        with self.database.session() as session:
            case = session.scalar(select(Case).where(Case.slug == slug))
            return self._case_dict(case) if case else None

    def list_sections(self, case_id: str) -> list[dict]:
        with self.database.session() as session:
            self._case(session, case_id)
            sections = session.scalars(
                select(CaseSection)
                .where(CaseSection.case_id == case_id)
                .order_by(CaseSection.display_order, CaseSection.created_at, CaseSection.id)
            ).all()
            return [self._section_dict(section) for section in sections]

    def create_section(self, *, case_id: str, title: str, display_order: int = 0) -> dict:
        with self.database.session() as session:
            self._case(session, case_id)
            section = CaseSection(
                id=new_id("section"),
                case_id=case_id,
                title=_title(title, "Section title"),
                display_order=_bounded_order(display_order),
            )
            session.add(section)
            session.flush()
            return self._section_dict(section)

    def update_section(self, section_id: str, *, title=_UNSET, display_order=_UNSET) -> dict:
        if title is _UNSET and display_order is _UNSET:
            raise ValueError("Provide a Section title or display_order")
        with self.database.session() as session:
            section = self._section(session, section_id, lock=True)
            changed = False
            if title is not _UNSET:
                section.title = _title(title, "Section title")
                changed = True
            if display_order is not _UNSET:
                section.display_order = _bounded_order(display_order)
                changed = True
            if changed:
                section.updated_at = utcnow()
                session.flush()
            return self._section_dict(section)

    def delete_section(self, section_id: str) -> None:
        with self.database.session() as session:
            section = self._section(session, section_id, lock=True)
            now = utcnow()
            session.execute(
                update(Thread)
                .where(Thread.section_id == section.id)
                .values(section_id=None, updated_at=now)
            )
            session.delete(section)
            session.flush()

    # ------------------------------------------------------------------
    # Thread hierarchy and relations

    def list_threads(self, case_id: str, *, state: str | None = None, limit: int = 50) -> list[dict]:
        if state and state not in _THREAD_STATES:
            raise ValueError("Unsupported Thread state")
        bounded = _bounded_limit(limit, default=50, maximum=200)
        with self.database.session() as session:
            self._case(session, case_id)
            statement = select(Thread).where(Thread.case_id == case_id)
            if state:
                statement = statement.where(Thread.state == state)
            threads = session.scalars(
                statement.order_by(Thread.display_order, Thread.created_at, Thread.id).limit(bounded)
            ).all()
            return [self._thread_summary(session, thread) for thread in threads]

    def create_thread(
        self,
        *,
        case_id: str,
        inquiry: str,
        actor: str,
        title: str | None = None,
        section_id: str | None = None,
        parent_thread_id: str | None = None,
        display_order: int = 0,
    ) -> dict:
        with self.database.session() as session:
            self._case(session, case_id)
            if parent_thread_id:
                # Serialize all Case-local hierarchy mutations before taking
                # either endpoint row lock, so reciprocal parent edits cannot
                # deadlock ahead of the cycle check.
                self._lock_thread_tree(session, case_id)
            if section_id:
                self._assert_section_in_case(session, section_id, case_id)
            if parent_thread_id:
                parent = self._thread(session, parent_thread_id, lock=True)
                if parent.case_id != case_id:
                    raise ValueError("Parent Thread must belong to the same Case")
            thread = Thread(
                id=new_id("thread"),
                case_id=case_id,
                section_id=section_id or None,
                parent_thread_id=parent_thread_id or None,
                inquiry=_required_text(inquiry, "Inquiry"),
                title=_title(title, "Thread title", allow_none=True) if title is not None else None,
                state="active",
                display_order=_bounded_order(display_order),
            )
            self._assert_parent_is_acyclic(session, case_id=case_id, thread_id=thread.id, parent_thread_id=thread.parent_thread_id)
            session.add(thread)
            session.flush()
            state_change = ThreadStateChange(
                id=new_id("threadstate"),
                thread_id=thread.id,
                change_number=1,
                prior_state=None,
                new_state="active",
                reason="Thread created",
                actor=_required_text(actor, "Actor", maximum=200),
                created_at=utcnow(),
            )
            session.add(state_change)
            session.flush()
            return {
                "thread": self._thread_summary(session, thread),
                "state_change": self._state_change_dict(state_change),
            }

    def get_thread(
        self,
        thread_id: str,
        *,
        current_read_limit: int = 50,
        state_history_limit: int = 100,
        resolution_limit: int = 50,
    ) -> dict:
        with self.database.session() as session:
            thread = self._thread(session, thread_id)
            return self._thread_detail(
                session,
                thread,
                current_read_limit=_bounded_limit(current_read_limit, default=50, maximum=50),
                state_history_limit=_bounded_limit(state_history_limit, default=100, maximum=100),
                resolution_limit=_bounded_limit(resolution_limit, default=50, maximum=50),
            )

    def update_thread(
        self,
        thread_id: str,
        *,
        title=_UNSET,
        section_id=_UNSET,
        parent_thread_id=_UNSET,
        display_order=_UNSET,
    ) -> dict:
        if all(value is _UNSET for value in (title, section_id, parent_thread_id, display_order)):
            raise ValueError("Provide a mutable Thread field")
        with self.database.session() as session:
            if parent_thread_id is not _UNSET:
                # Read the immutable Case scope first, then take the
                # Case-scoped advisory lock before either the Thread or a
                # proposed parent is row-locked.  This prevents concurrent
                # reciprocal parent updates from deadlocking before the
                # recursive cycle check can reject one of them.
                existing_thread = self._thread(session, thread_id)
                self._lock_thread_tree(session, existing_thread.case_id)
            thread = self._thread(session, thread_id, lock=True)
            if title is not _UNSET:
                thread.title = _title(title, "Thread title", allow_none=True)
            if section_id is not _UNSET:
                if section_id:
                    self._assert_section_in_case(session, section_id, thread.case_id)
                thread.section_id = section_id or None
            if parent_thread_id is not _UNSET:
                if parent_thread_id:
                    parent = self._thread(session, parent_thread_id, lock=True)
                    if parent.case_id != thread.case_id:
                        raise ValueError("Parent Thread must belong to the same Case")
                self._assert_parent_is_acyclic(
                    session,
                    case_id=thread.case_id,
                    thread_id=thread.id,
                    parent_thread_id=parent_thread_id or None,
                )
                thread.parent_thread_id = parent_thread_id or None
            if display_order is not _UNSET:
                thread.display_order = _bounded_order(display_order)
            thread.updated_at = utcnow()
            session.flush()
            return self._thread_summary(session, thread)

    def create_thread_relation(
        self,
        *,
        source_thread_id: str,
        target_thread_id: str,
        relation_type: str,
        rationale: str,
        actor: str,
    ) -> tuple[dict, bool]:
        if relation_type not in _RELATION_TYPES:
            raise ValueError("Unsupported Thread relation type")
        with self.database.session() as session:
            source = self._thread(session, source_thread_id, lock=True)
            target = self._thread(session, target_thread_id, lock=True)
            if source.case_id != target.case_id:
                raise ValueError("Both Threads must belong to the same Case")
            if source.id == target.id:
                raise ValueError("A Thread relation requires two distinct Threads")
            normalized_rationale = _required_text(rationale, "Relation rationale")
            normalized_actor = _required_text(actor, "Actor", maximum=200)
            existing = session.scalar(
                select(ThreadRelation)
                .where(
                    ThreadRelation.source_thread_id == source.id,
                    ThreadRelation.target_thread_id == target.id,
                    ThreadRelation.relation_type == relation_type,
                    ThreadRelation.retired_at.is_(None),
                )
                .with_for_update()
            )
            if existing:
                if existing.rationale == normalized_rationale and existing.created_by == normalized_actor:
                    return self._relation_dict(existing), False
                raise InvestigationConflictError("An active Thread relation already exists with different details")
            relation = ThreadRelation(
                id=new_id("threadrel"),
                case_id=source.case_id,
                source_thread_id=source.id,
                target_thread_id=target.id,
                relation_type=relation_type,
                rationale=normalized_rationale,
                created_by=normalized_actor,
            )
            session.add(relation)
            session.flush()
            return self._relation_dict(relation), True

    def retire_thread_relation(self, relation_id: str, *, actor: str, reason: str) -> tuple[dict, bool]:
        normalized_actor = _required_text(actor, "Actor", maximum=200)
        normalized_reason = _required_text(reason, "Retirement reason")
        with self.database.session() as session:
            relation = session.scalar(select(ThreadRelation).where(ThreadRelation.id == relation_id).with_for_update())
            if relation is None:
                raise InvestigationNotFoundError(f"Unknown Thread relation: {relation_id}")
            if relation.retired_at is not None:
                if relation.retired_by == normalized_actor and relation.retirement_reason == normalized_reason:
                    return self._relation_dict(relation), False
                raise InvestigationConflictError("Thread relation has already been retired")
            relation.retired_at = utcnow()
            relation.retired_by = normalized_actor
            relation.retirement_reason = normalized_reason
            session.flush()
            return self._relation_dict(relation), True

    # ------------------------------------------------------------------
    # Current Reads and state / Resolution history

    def list_current_reads(self, thread_id: str, *, limit: int = 50) -> list[dict]:
        with self.database.session() as session:
            self._thread(session, thread_id)
            reads = session.scalars(
                select(ThreadCurrentRead)
                .where(ThreadCurrentRead.thread_id == thread_id)
                .order_by(ThreadCurrentRead.revision_number.desc(), ThreadCurrentRead.id)
                .limit(_bounded_limit(limit, default=50, maximum=50))
            ).all()
            return [self._current_read_dict(session, current_read) for current_read in reads]

    def append_current_read(
        self,
        *,
        thread_id: str,
        expected_revision_number: int,
        assessment: str,
        uncertainty_summary: str = "",
        next_move: str = "",
        change_reason: str,
        authoring_actor: str,
        authoring_model: str | None = None,
        references: list[dict] | None = None,
    ) -> dict:
        if isinstance(expected_revision_number, bool) or not isinstance(expected_revision_number, int) or expected_revision_number < 0:
            raise ValueError("expected_revision_number must be a non-negative integer")
        references = list(references or [])
        if len(references) > 50:
            raise ValueError("Current Read may include at most 50 references")
        with self.database.session() as session:
            thread = self._thread(session, thread_id, lock=True)
            if thread.state not in {"active", "waiting"}:
                raise InvestigationConflictError("Reopen a Resolved or Dead Thread before appending a Current Read")
            latest = self._latest_current_read(session, thread.id)
            latest_number = latest.revision_number if latest else 0
            if expected_revision_number != latest_number:
                raise InvestigationConflictError("Current Read revision is stale")

            normalized_refs = self._validate_current_read_refs(
                session,
                case_id=thread.case_id,
                references=references,
            )
            current_read = ThreadCurrentRead(
                id=new_id("currentread"),
                thread_id=thread.id,
                revision_number=latest_number + 1,
                assessment=_required_text(assessment, "Assessment"),
                uncertainty_summary=_optional_text(uncertainty_summary, "Uncertainty summary"),
                next_move=_optional_text(next_move, "Next move"),
                change_reason=_required_text(change_reason, "Change reason"),
                authoring_actor=_required_text(authoring_actor, "Authoring actor", maximum=200),
                authoring_model=_optional_text(authoring_model, "Authoring model", maximum=200) or None,
            )
            session.add(current_read)
            session.flush()
            for reference in normalized_refs:
                session.add(
                    ThreadCurrentReadRef(
                        id=new_id("currentreadref"),
                        current_read_id=current_read.id,
                        page_id=reference.get("page_id"),
                        finding_id=reference.get("finding_id"),
                        finding_content_sha256=reference.get("finding_content_sha256"),
                        finding_updated_at=reference.get("finding_updated_at"),
                        note=reference["note"],
                        display_order=reference["display_order"],
                    )
                )
            thread.updated_at = utcnow()
            session.flush()
            return self._current_read_dict(session, current_read)

    def transition_thread_state(
        self,
        *,
        thread_id: str,
        expected_state: str,
        new_state: str,
        reason: str,
        actor: str,
        requested_input: str | None = None,
        decline_consequence: str | None = None,
        recommendation: str | None = None,
    ) -> dict:
        if new_state not in {"active", "waiting", "dead"}:
            raise ValueError("Use Resolution acceptance to move a Thread to Resolved")
        with self.database.session() as session:
            thread = self._thread(session, thread_id, lock=True)
            self._require_expected_state(thread, expected_state)
            allowed = {
                "active": {"waiting", "dead"},
                "waiting": {"active", "dead"},
            }
            if new_state not in allowed.get(thread.state, set()):
                raise InvestigationConflictError("Unsupported Thread state transition")
            waiting_fields = self._validate_waiting_fields(
                new_state=new_state,
                requested_input=requested_input,
                decline_consequence=decline_consequence,
                recommendation=recommendation,
            )
            state_change = self._append_state_change(
                session,
                thread=thread,
                new_state=new_state,
                reason=_required_text(reason, "Transition reason"),
                actor=_required_text(actor, "Actor", maximum=200),
                **waiting_fields,
            )
            session.flush()
            return {"thread": self._thread_summary(session, thread), "state_change": self._state_change_dict(state_change)}

    def accept_resolution(
        self,
        *,
        thread_id: str,
        expected_state: str,
        basis_current_read_id: str,
        statement: str,
        remaining_uncertainty: str = "",
        stop_reason: str,
        accepted_by: str,
        supersedes_resolution_id: str | None = None,
        supersession_reason: str | None = None,
    ) -> dict:
        """Record an attributed HTTP/UI acceptance; this is not an auth boundary."""
        with self.database.session() as session:
            thread = self._thread(session, thread_id, lock=True)
            self._require_expected_state(thread, expected_state)
            if thread.state not in {"active", "waiting"}:
                raise InvestigationConflictError("Only Active or Waiting Threads can be resolved")
            latest_read = self._latest_current_read(session, thread.id)
            if latest_read is None or latest_read.id != basis_current_read_id:
                raise InvestigationConflictError("Resolution must use the latest Current Read")
            ref_count = session.scalar(
                select(func.count()).select_from(ThreadCurrentReadRef).where(
                    ThreadCurrentReadRef.current_read_id == latest_read.id
                )
            )
            if not ref_count:
                raise InvestigationConflictError("M1 Resolution basis requires at least one Current Read reference")

            prior_resolution = session.scalar(
                select(Resolution)
                .where(Resolution.thread_id == thread.id)
                .order_by(Resolution.revision_number.desc(), Resolution.id)
                .limit(1)
                .with_for_update()
            )
            if prior_resolution is None:
                if supersedes_resolution_id or (supersession_reason and supersession_reason.strip()):
                    raise ValueError("The first Resolution cannot supersede another Resolution")
                revision_number = 1
                supersedes_resolution_id = None
                normalized_supersession_reason = None
            else:
                if supersedes_resolution_id != prior_resolution.id:
                    raise InvestigationConflictError("Resolution must supersede the immediately prior Resolution")
                prior_basis = session.get(ThreadCurrentRead, prior_resolution.basis_current_read_id)
                if prior_basis is None or latest_read.revision_number <= prior_basis.revision_number:
                    raise InvestigationConflictError("Later Resolution requires a newer Current Read")
                revision_number = prior_resolution.revision_number + 1
                normalized_supersession_reason = _required_text(supersession_reason, "Supersession reason")

            now = utcnow()
            resolution = Resolution(
                id=new_id("resolution"),
                thread_id=thread.id,
                revision_number=revision_number,
                basis_current_read_id=latest_read.id,
                statement=_required_text(statement, "Resolution statement"),
                remaining_uncertainty=_optional_text(remaining_uncertainty, "Remaining uncertainty"),
                stop_reason=_required_text(stop_reason, "Stop reason"),
                supersedes_resolution_id=supersedes_resolution_id,
                supersession_reason=normalized_supersession_reason,
                accepted_by=_required_text(accepted_by, "Accepted by", maximum=200),
                accepted_at=now,
                created_at=now,
            )
            session.add(resolution)
            session.flush()
            state_change = self._append_state_change(
                session,
                thread=thread,
                new_state="resolved",
                reason="Resolution accepted",
                actor=resolution.accepted_by,
                resolution_id=resolution.id,
            )
            session.flush()
            return {
                "thread": self._thread_summary(session, thread),
                "resolution": self._resolution_dict(resolution),
                "state_change": self._state_change_dict(state_change),
            }

    def reopen_thread(self, *, thread_id: str, expected_state: str, reason: str, actor: str) -> dict:
        with self.database.session() as session:
            thread = self._thread(session, thread_id, lock=True)
            self._require_expected_state(thread, expected_state)
            if thread.state not in {"resolved", "dead"}:
                raise InvestigationConflictError("Only Resolved or Dead Threads can be reopened")
            state_change = self._append_state_change(
                session,
                thread=thread,
                new_state="active",
                reason=_required_text(reason, "Reopening reason"),
                actor=_required_text(actor, "Actor", maximum=200),
            )
            session.flush()
            return {"thread": self._thread_summary(session, thread), "state_change": self._state_change_dict(state_change)}

    # ------------------------------------------------------------------
    # Finding sidecar lineage

    def get_finding_contributions(self, finding_id: str, *, include_withdrawn: bool = True) -> dict:
        with self.database.session() as session:
            finding = self._finding(session, finding_id)
            statement = select(FindingContribution).where(FindingContribution.finding_id == finding.id)
            if not include_withdrawn:
                statement = statement.where(FindingContribution.withdrawn_at.is_(None))
            contributions = session.scalars(
                statement.order_by(FindingContribution.display_order, FindingContribution.created_at, FindingContribution.id)
            ).all()
            return {
                "finding": self._finding_summary(finding),
                "contributions": [self._contribution_dict(session, contribution) for contribution in contributions],
            }

    def add_finding_contribution(
        self,
        *,
        finding_id: str,
        thread_id: str,
        contribution_note: str,
        created_by: str,
        resolution_id: str | None = None,
        display_order: int = 0,
    ) -> tuple[dict, bool]:
        with self.database.session() as session:
            finding = self._finding(session, finding_id, lock=True)
            thread = self._thread(session, thread_id, lock=True)
            if finding.case_id != thread.case_id:
                raise ValueError("Finding and Thread must belong to the same Case")
            resolution_id = resolution_id or None
            if resolution_id:
                resolution = session.get(Resolution, resolution_id)
                if resolution is None:
                    raise InvestigationNotFoundError(f"Unknown Resolution: {resolution_id}")
                if resolution.thread_id != thread.id:
                    raise ValueError("Resolution must belong to the contributing Thread")
            normalized_note = _required_text(contribution_note, "Contribution note")
            normalized_actor = _required_text(created_by, "Created by", maximum=200)
            statement = select(FindingContribution).where(
                FindingContribution.finding_id == finding.id,
                FindingContribution.thread_id == thread.id,
                FindingContribution.withdrawn_at.is_(None),
            )
            if resolution_id:
                statement = statement.where(FindingContribution.resolution_id == resolution_id)
            else:
                statement = statement.where(FindingContribution.resolution_id.is_(None))
            existing = session.scalar(statement.with_for_update())
            if existing:
                if (
                    existing.contribution_note == normalized_note
                    and existing.display_order == _bounded_order(display_order)
                    and existing.created_by == normalized_actor
                ):
                    return self._contribution_dict(session, existing), False
                raise InvestigationConflictError("An active Finding contribution already exists with different details")
            contribution = FindingContribution(
                id=new_id("findingcontrib"),
                finding_id=finding.id,
                thread_id=thread.id,
                resolution_id=resolution_id,
                contribution_note=normalized_note,
                display_order=_bounded_order(display_order),
                created_by=normalized_actor,
            )
            session.add(contribution)
            session.flush()
            return self._contribution_dict(session, contribution), True

    def withdraw_finding_contribution(
        self,
        *,
        finding_id: str,
        contribution_id: str,
        actor: str,
        reason: str,
    ) -> tuple[dict, bool]:
        normalized_actor = _required_text(actor, "Actor", maximum=200)
        normalized_reason = _required_text(reason, "Withdrawal reason")
        with self.database.session() as session:
            self._finding(session, finding_id)
            contribution = session.scalar(
                select(FindingContribution)
                .where(FindingContribution.id == contribution_id)
                .with_for_update()
            )
            if contribution is None:
                raise InvestigationNotFoundError(f"Unknown Finding contribution: {contribution_id}")
            if contribution.finding_id != finding_id:
                raise ValueError("Finding contribution does not belong to this Finding")
            if contribution.withdrawn_at is not None:
                if contribution.withdrawn_by == normalized_actor and contribution.withdrawal_reason == normalized_reason:
                    return self._contribution_dict(session, contribution), False
                raise InvestigationConflictError("Finding contribution has already been withdrawn")
            contribution.withdrawn_at = utcnow()
            contribution.withdrawn_by = normalized_actor
            contribution.withdrawal_reason = normalized_reason
            session.flush()
            return self._contribution_dict(session, contribution), True

    # ------------------------------------------------------------------
    # Case Brief projection

    def get_case_brief(self, case_id: str) -> dict:
        with self.database.session() as session:
            case = self._case(session, case_id)
            latest_read_numbers = (
                select(
                    ThreadCurrentRead.thread_id,
                    func.max(ThreadCurrentRead.revision_number).label("revision_number"),
                )
                .group_by(ThreadCurrentRead.thread_id)
                .subquery()
            )
            picture = session.execute(
                select(ThreadCurrentRead, Thread)
                .join(Thread, Thread.id == ThreadCurrentRead.thread_id)
                .join(
                    latest_read_numbers,
                    (latest_read_numbers.c.thread_id == ThreadCurrentRead.thread_id)
                    & (latest_read_numbers.c.revision_number == ThreadCurrentRead.revision_number),
                )
                .where(
                    Thread.case_id == case.id,
                    Thread.state != "dead",
                )
                .order_by(ThreadCurrentRead.created_at.desc(), ThreadCurrentRead.id)
                .limit(5)
            ).all()
            active_threads = session.scalars(
                select(Thread)
                .where(Thread.case_id == case.id, Thread.state == "active")
                .order_by(Thread.updated_at.desc(), Thread.display_order, Thread.id)
                .limit(10)
            ).all()
            waiting_threads = session.scalars(
                select(Thread)
                .where(Thread.case_id == case.id, Thread.state == "waiting")
                .order_by(Thread.updated_at.desc(), Thread.id)
                .limit(10)
            ).all()
            findings = session.scalars(
                select(Finding)
                .join(FindingContribution, FindingContribution.finding_id == Finding.id)
                .where(
                    Finding.case_id == case.id,
                    FindingContribution.withdrawn_at.is_(None),
                )
                .distinct()
                .order_by(Finding.updated_at.desc(), Finding.id)
                .limit(10)
            ).all()

            brief = {
                "case": self._case_dict(case),
                "current_picture": [self._thread_summary(session, thread) for _read, thread in picture],
                "most_active_threads": [self._thread_summary(session, thread) for thread in active_threads],
                "needs_you": [self._needs_you_dict(session, thread) for thread in waiting_threads],
                "important_findings": [self._brief_finding_dict(session, finding) for finding in findings],
            }

        coverage = self.repository.get_case_coverage(case_id)
        coverage["absence_qualification"] = self._absence_qualification(coverage)
        brief["coverage"] = coverage
        if self.operations is None:
            brief["operational_attention"] = None
        else:
            pulse = self.operations.get_case_pulse(case_id)
            brief["operational_attention"] = (
                {
                    "attention_required": pulse.get("attention_required"),
                    "attention_reasons": pulse.get("attention_reasons"),
                    "coverage_qualification": pulse.get("coverage_qualification"),
                }
                if pulse is not None
                else None
            )
        return brief

    # ------------------------------------------------------------------
    # Internal validation and serialization helpers

    def _case(self, session, case_id: str, *, lock: bool = False) -> Case:
        statement = select(Case).where(Case.id == case_id)
        if lock:
            statement = statement.with_for_update()
        case = session.scalar(statement)
        if case is None:
            raise InvestigationNotFoundError(f"Unknown Case: {case_id}")
        return case

    def _section(self, session, section_id: str, *, lock: bool = False) -> CaseSection:
        statement = select(CaseSection).where(CaseSection.id == section_id)
        if lock:
            statement = statement.with_for_update()
        section = session.scalar(statement)
        if section is None:
            raise InvestigationNotFoundError(f"Unknown Section: {section_id}")
        return section

    def _thread(self, session, thread_id: str, *, lock: bool = False) -> Thread:
        statement = select(Thread).where(Thread.id == thread_id)
        if lock:
            statement = statement.with_for_update()
        thread = session.scalar(statement)
        if thread is None:
            raise InvestigationNotFoundError(f"Unknown Thread: {thread_id}")
        return thread

    def _finding(self, session, finding_id: str, *, lock: bool = False) -> Finding:
        statement = select(Finding).where(Finding.id == finding_id)
        if lock:
            statement = statement.with_for_update()
        finding = session.scalar(statement)
        if finding is None:
            raise InvestigationNotFoundError(f"Unknown Finding: {finding_id}")
        return finding

    def _assert_section_in_case(self, session, section_id: str, case_id: str) -> CaseSection:
        section = self._section(session, section_id)
        if section.case_id != case_id:
            raise ValueError("Section must belong to the same Case")
        return section

    @staticmethod
    def _case_dict(case: Case) -> dict:
        return {
            "id": case.id,
            "slug": case.slug,
            "title": case.name,
            "purpose": case.purpose,
            "research_questions": case.research_questions,
            "source_policy": case.source_policy,
            "created_at": _iso(case.created_at),
        }

    @staticmethod
    def _section_dict(section: CaseSection) -> dict:
        return {
            "id": section.id,
            "case_id": section.case_id,
            "title": section.title,
            "display_order": section.display_order,
            "created_at": _iso(section.created_at),
            "updated_at": _iso(section.updated_at),
        }

    @staticmethod
    def _relation_dict(relation: ThreadRelation) -> dict:
        return {
            "id": relation.id,
            "case_id": relation.case_id,
            "source_thread_id": relation.source_thread_id,
            "target_thread_id": relation.target_thread_id,
            "relation_type": relation.relation_type,
            "rationale": relation.rationale,
            "created_by": relation.created_by,
            "created_at": _iso(relation.created_at),
            "retired_at": _iso(relation.retired_at),
            "retired_by": relation.retired_by,
            "retirement_reason": relation.retirement_reason,
        }

    @staticmethod
    def _state_change_dict(change: ThreadStateChange) -> dict:
        return {
            "id": change.id,
            "thread_id": change.thread_id,
            "change_number": change.change_number,
            "prior_state": change.prior_state,
            "new_state": change.new_state,
            "reason": change.reason,
            "actor": change.actor,
            "requested_input": change.requested_input,
            "decline_consequence": change.decline_consequence,
            "recommendation": change.recommendation,
            "resolution_id": change.resolution_id,
            "created_at": _iso(change.created_at),
        }

    @staticmethod
    def _resolution_dict(resolution: Resolution) -> dict:
        return {
            "id": resolution.id,
            "thread_id": resolution.thread_id,
            "revision_number": resolution.revision_number,
            "basis_current_read_id": resolution.basis_current_read_id,
            "statement": resolution.statement,
            "remaining_uncertainty": resolution.remaining_uncertainty,
            "stop_reason": resolution.stop_reason,
            "supersedes_resolution_id": resolution.supersedes_resolution_id,
            "supersession_reason": resolution.supersession_reason,
            "accepted_by": resolution.accepted_by,
            "accepted_at": _iso(resolution.accepted_at),
            "created_at": _iso(resolution.created_at),
        }

    @staticmethod
    def _finding_summary(finding: Finding) -> dict:
        return {
            "id": finding.id,
            "case_id": finding.case_id,
            "title": finding.title,
            "question": finding.question,
            "legacy_status": finding.status,
            "current_assessment": finding.current_assessment,
            "citations": finding.citations,
            "path": finding.path,
            "content_sha256": _finding_sha256(finding),
            "created_at": _iso(finding.created_at),
            "updated_at": _iso(finding.updated_at),
        }

    def _latest_current_read(self, session, thread_id: str) -> ThreadCurrentRead | None:
        return session.scalar(
            select(ThreadCurrentRead)
            .where(ThreadCurrentRead.thread_id == thread_id)
            .order_by(ThreadCurrentRead.revision_number.desc(), ThreadCurrentRead.id)
            .limit(1)
        )

    def _latest_state_change(self, session, thread_id: str) -> ThreadStateChange | None:
        return session.scalar(
            select(ThreadStateChange)
            .where(ThreadStateChange.thread_id == thread_id)
            .order_by(ThreadStateChange.change_number.desc(), ThreadStateChange.id)
            .limit(1)
        )

    def _current_resolution(self, session, thread: Thread) -> Resolution | None:
        if thread.state != "resolved":
            return None
        latest_change = self._latest_state_change(session, thread.id)
        if latest_change is None or latest_change.new_state != "resolved" or not latest_change.resolution_id:
            return None
        return session.get(Resolution, latest_change.resolution_id)

    def _thread_summary(self, session, thread: Thread) -> dict:
        latest_read = self._latest_current_read(session, thread.id)
        resolution = self._current_resolution(session, thread)
        return {
            "id": thread.id,
            "case_id": thread.case_id,
            "section_id": thread.section_id,
            "parent_thread_id": thread.parent_thread_id,
            "inquiry": thread.inquiry,
            "title": thread.title,
            "state": thread.state,
            "display_order": thread.display_order,
            "current_read": self._current_read_dict(session, latest_read) if latest_read else None,
            "current_resolution": self._resolution_dict(resolution) if resolution else None,
            "created_at": _iso(thread.created_at),
            "updated_at": _iso(thread.updated_at),
        }

    def _thread_detail(self, session, thread: Thread, *, current_read_limit: int, state_history_limit: int, resolution_limit: int) -> dict:
        detail = self._thread_summary(session, thread)
        reads = session.scalars(
            select(ThreadCurrentRead)
            .where(ThreadCurrentRead.thread_id == thread.id)
            .order_by(ThreadCurrentRead.revision_number.desc(), ThreadCurrentRead.id)
            .limit(current_read_limit)
        ).all()
        states = session.scalars(
            select(ThreadStateChange)
            .where(ThreadStateChange.thread_id == thread.id)
            .order_by(ThreadStateChange.change_number, ThreadStateChange.id)
            .limit(state_history_limit)
        ).all()
        resolutions = session.scalars(
            select(Resolution)
            .where(Resolution.thread_id == thread.id)
            .order_by(Resolution.revision_number.desc(), Resolution.id)
            .limit(resolution_limit)
        ).all()
        children = session.scalars(
            select(Thread)
            .where(Thread.parent_thread_id == thread.id)
            .order_by(Thread.display_order, Thread.created_at, Thread.id)
        ).all()
        outgoing = session.scalars(
            select(ThreadRelation)
            .where(ThreadRelation.source_thread_id == thread.id)
            .order_by(ThreadRelation.created_at, ThreadRelation.id)
        ).all()
        incoming = session.scalars(
            select(ThreadRelation)
            .where(ThreadRelation.target_thread_id == thread.id)
            .order_by(ThreadRelation.created_at, ThreadRelation.id)
        ).all()
        contributions = session.scalars(
            select(FindingContribution)
            .where(FindingContribution.thread_id == thread.id, FindingContribution.withdrawn_at.is_(None))
            .order_by(FindingContribution.display_order, FindingContribution.created_at, FindingContribution.id)
        ).all()
        detail.update(
            {
                "current_reads": [self._current_read_dict(session, current_read) for current_read in reads],
                "state_history": [self._state_change_dict(change) for change in states],
                "resolutions": [self._resolution_dict(resolution) for resolution in resolutions],
                "children": [self._thread_summary(session, child) for child in children],
                "outgoing_relations": [self._relation_dict(relation) for relation in outgoing],
                "incoming_relations": [self._relation_dict(relation) for relation in incoming],
                "finding_contributions": [self._contribution_dict(session, contribution) for contribution in contributions],
            }
        )
        return detail

    def _current_read_dict(self, session, current_read: ThreadCurrentRead) -> dict:
        refs = session.scalars(
            select(ThreadCurrentReadRef)
            .where(ThreadCurrentReadRef.current_read_id == current_read.id)
            .order_by(ThreadCurrentReadRef.display_order, ThreadCurrentReadRef.id)
        ).all()
        return {
            "id": current_read.id,
            "thread_id": current_read.thread_id,
            "revision_number": current_read.revision_number,
            "assessment": current_read.assessment,
            "uncertainty_summary": current_read.uncertainty_summary,
            "next_move": current_read.next_move,
            "change_reason": current_read.change_reason,
            "authoring_actor": current_read.authoring_actor,
            "authoring_model": current_read.authoring_model,
            "created_at": _iso(current_read.created_at),
            "references": [self._current_read_ref_dict(session, reference) for reference in refs],
        }

    def _current_read_ref_dict(self, session, reference: ThreadCurrentReadRef) -> dict:
        payload = {
            "id": reference.id,
            "current_read_id": reference.current_read_id,
            "note": reference.note,
            "display_order": reference.display_order,
            "created_at": _iso(reference.created_at),
        }
        if reference.page_id:
            row = session.execute(
                select(Page, Document)
                .join(Document, Document.id == Page.document_id)
                .where(Page.id == reference.page_id)
            ).one_or_none()
            if row is None:
                payload.update({"target_type": "page", "page_id": reference.page_id, "target_missing": True})
                return payload
            page, document = row
            payload.update(
                {
                    "target_type": "page",
                    "page_id": page.id,
                    "document_id": document.id,
                    "document_title": document.title,
                    "page_number": page.page_number,
                    "source_label": page.source_label,
                    "asset_sha256": document.asset_sha256,
                    "lightbox_url": f"{self.repository.base_url}/lightbox/pages/{page.id}",
                    "target_changed": False,
                }
            )
            return payload
        finding = session.get(Finding, reference.finding_id)
        if finding is None:
            payload.update({"target_type": "finding", "finding_id": reference.finding_id, "target_missing": True})
            return payload
        current_hash = _finding_sha256(finding)
        payload.update(
            {
                "target_type": "finding",
                "finding_id": finding.id,
                "finding": self._finding_summary(finding),
                "observed_content_sha256": reference.finding_content_sha256,
                "observed_updated_at": _iso(reference.finding_updated_at),
                "target_changed": (
                    current_hash != reference.finding_content_sha256 or finding.updated_at != reference.finding_updated_at
                ),
            }
        )
        return payload

    def _contribution_dict(self, session, contribution: FindingContribution) -> dict:
        thread = session.get(Thread, contribution.thread_id)
        resolution = session.get(Resolution, contribution.resolution_id) if contribution.resolution_id else None
        return {
            "id": contribution.id,
            "finding_id": contribution.finding_id,
            "thread_id": contribution.thread_id,
            "thread_title": thread.title if thread else None,
            "resolution_id": contribution.resolution_id,
            "resolution_revision_number": resolution.revision_number if resolution else None,
            "contribution_note": contribution.contribution_note,
            "display_order": contribution.display_order,
            "created_by": contribution.created_by,
            "created_at": _iso(contribution.created_at),
            "withdrawn_at": _iso(contribution.withdrawn_at),
            "withdrawn_by": contribution.withdrawn_by,
            "withdrawal_reason": contribution.withdrawal_reason,
        }

    def _needs_you_dict(self, session, thread: Thread) -> dict:
        latest = self._latest_state_change(session, thread.id)
        payload = self._thread_summary(session, thread)
        payload["waiting_details"] = self._state_change_dict(latest) if latest and latest.new_state == "waiting" else None
        return payload

    def _brief_finding_dict(self, session, finding: Finding) -> dict:
        contributions = session.scalars(
            select(FindingContribution)
            .where(FindingContribution.finding_id == finding.id, FindingContribution.withdrawn_at.is_(None))
            .order_by(FindingContribution.display_order, FindingContribution.created_at, FindingContribution.id)
        ).all()
        return {
            **self._finding_summary(finding),
            "contributions": [self._contribution_dict(session, contribution) for contribution in contributions],
        }

    def _validate_current_read_refs(self, session, *, case_id: str, references: list[dict]) -> list[dict]:
        validated: list[dict] = []
        seen_targets: set[tuple[str, str]] = set()
        for raw_reference in references:
            if not isinstance(raw_reference, dict):
                raise ValueError("Current Read references must be objects")
            page_id = raw_reference.get("page_id") or None
            finding_id = raw_reference.get("finding_id") or None
            if bool(page_id) == bool(finding_id):
                raise ValueError("Current Read reference requires exactly one page_id or finding_id")
            note = _required_text(raw_reference.get("note"), "Reference note")
            display_order = _bounded_order(raw_reference.get("display_order", 0))
            if page_id:
                page = session.get(Page, page_id)
                if page is None:
                    raise InvestigationNotFoundError(f"Unknown Page: {page_id}")
                document = session.get(Document, page.document_id)
                if document is None or document.case_id != case_id:
                    raise ValueError("Page reference must belong to the Thread Case")
                target = ("page", page_id)
                reference = {"page_id": page_id, "note": note, "display_order": display_order}
            else:
                finding = session.get(Finding, finding_id)
                if finding is None:
                    raise InvestigationNotFoundError(f"Unknown Finding: {finding_id}")
                if finding.case_id != case_id:
                    raise ValueError("Finding reference must belong to the Thread Case")
                target = ("finding", finding_id)
                reference = {
                    "finding_id": finding_id,
                    "finding_content_sha256": _finding_sha256(finding),
                    "finding_updated_at": finding.updated_at,
                    "note": note,
                    "display_order": display_order,
                }
            if target in seen_targets:
                raise InvestigationConflictError("A Current Read cannot duplicate a reference target")
            seen_targets.add(target)
            validated.append(reference)
        return validated

    def _validate_waiting_fields(
        self,
        *,
        new_state: str,
        requested_input: str | None,
        decline_consequence: str | None,
        recommendation: str | None,
    ) -> dict:
        supplied_non_waiting = any(
            value is not None and str(value).strip()
            for value in (requested_input, decline_consequence, recommendation)
        )
        if new_state != "waiting":
            if supplied_non_waiting:
                raise ValueError("Waiting details are allowed only when entering Waiting")
            return {
                "requested_input": None,
                "decline_consequence": None,
                "recommendation": None,
            }
        return {
            "requested_input": _required_text(requested_input, "Requested input"),
            "decline_consequence": _required_text(decline_consequence, "Decline consequence"),
            "recommendation": _optional_text(recommendation, "Recommendation") or None,
        }

    def _append_state_change(
        self,
        session,
        *,
        thread: Thread,
        new_state: str,
        reason: str,
        actor: str,
        requested_input: str | None = None,
        decline_consequence: str | None = None,
        recommendation: str | None = None,
        resolution_id: str | None = None,
    ) -> ThreadStateChange:
        latest = self._latest_state_change(session, thread.id)
        if latest is None:
            raise InvestigationConflictError("Thread state history is incomplete")
        state_change = ThreadStateChange(
            id=new_id("threadstate"),
            thread_id=thread.id,
            change_number=latest.change_number + 1,
            prior_state=thread.state,
            new_state=new_state,
            reason=reason,
            actor=actor,
            requested_input=requested_input,
            decline_consequence=decline_consequence,
            recommendation=recommendation,
            resolution_id=resolution_id,
            created_at=utcnow(),
        )
        session.add(state_change)
        thread.state = new_state
        thread.updated_at = state_change.created_at
        return state_change

    @staticmethod
    def _require_expected_state(thread: Thread, expected_state: str) -> None:
        if expected_state != thread.state:
            raise InvestigationConflictError("Thread state is stale")

    @staticmethod
    def _lock_thread_tree(session, case_id: str) -> None:
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": f"m1-thread-tree:{case_id}"},
        )

    def _assert_parent_is_acyclic(self, session, *, case_id: str, thread_id: str, parent_thread_id: str | None) -> None:
        if parent_thread_id is None:
            return
        if parent_thread_id == thread_id:
            raise InvestigationConflictError("A Thread cannot be its own parent")
        ancestor_ids = set(
            session.execute(
                text(
                    """
                    WITH RECURSIVE ancestors(id, parent_thread_id) AS (
                        SELECT id, parent_thread_id
                        FROM threads
                        WHERE id = :parent_thread_id AND case_id = :case_id
                        UNION
                        SELECT candidate.id, candidate.parent_thread_id
                        FROM threads AS candidate
                        JOIN ancestors ON candidate.id = ancestors.parent_thread_id
                        WHERE candidate.case_id = :case_id
                    )
                    SELECT id FROM ancestors
                    """
                ),
                {"parent_thread_id": parent_thread_id, "case_id": case_id},
            ).scalars()
        )
        if thread_id in ancestor_ids:
            raise InvestigationConflictError("Thread parent relationship would create a cycle")

    @staticmethod
    def _absence_qualification(coverage: dict) -> str:
        def page_count(count, label):
            return f"{count} {label} {'page' if count == 1 else 'pages'}"

        page_counts = ", ".join(
            (
                page_count(coverage["pending_ocr_pages"], "pending OCR"),
                page_count(coverage["quarantined_ocr_pages"], "quarantined OCR"),
                page_count(coverage["failed_ocr_pages"], "failed OCR"),
                page_count(coverage["unclassified_pages"], "unclassified"),
                page_count(coverage["blank_pages"], "blank"),
            )
        )
        return (
            f"Search covers {coverage['searchable_pages']} of {coverage['known_pages']} known pages; "
            f"{coverage['unsearchable_pages']} pages are not searchable, including {page_counts}; "
            f"{coverage['failed_captures']} captures failed, and "
            f"{coverage['quarantined_documents']} documents are quarantined. "
            "A missing match is not evidence of absence outside that searchable scope."
        )
