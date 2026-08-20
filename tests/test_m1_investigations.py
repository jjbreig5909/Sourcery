from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from m1_fixture import build_m1_context
from sourcery.corkboard import CorkboardService
from sourcery.database import Database
from sourcery.investigations import InvestigationConflictError
from sourcery.jobs import JobQueue
from sourcery.models import (
    Capture,
    Document,
    Finding,
    FindingContribution,
    Page,
    Passage,
    Thread,
    ThreadCurrentRead,
    ThreadStateChange,
)
from sourcery.repository import Repository


@pytest.fixture
def m1_context(database):
    return build_m1_context(database)


def _thread(service, case_id, *, title="M1 thread", inquiry="What does this bounded evidence show?"):
    return service.create_thread(
        case_id=case_id,
        title=title,
        inquiry=inquiry,
        actor="m1-test",
    )["thread"]


def _read(service, thread_id, *, expected_revision_number=0, page_id=None, finding_id=None):
    reference = {"note": "Exact M1 fixture evidence.", "display_order": 0}
    if page_id:
        reference["page_id"] = page_id
    if finding_id:
        reference["finding_id"] = finding_id
    return service.append_current_read(
        thread_id=thread_id,
        expected_revision_number=expected_revision_number,
        assessment="The bounded fixture supports the present M1 assessment.",
        uncertainty_summary="The fixture is intentionally narrow.",
        next_move="Inspect the exact preserved Page.",
        change_reason="Initial M1 assessment." if expected_revision_number == 0 else "New bounded evidence context.",
        authoring_actor="m1-test",
        references=[reference] if page_id or finding_id else [],
    )


def test_case_creation_keeps_legacy_shape_and_title_only_fill_only_defaults(database):
    repository = Repository(database)

    title_only = repository.create_case(name="M1 Title Only")
    filled = repository.create_case(
        name="M1 Title Only",
        purpose="A later validated manifest fills only default metadata.",
        research_questions=["What does the bounded Case contain?"],
        source_policy={"approved_hosts": ["example.test"]},
    )
    preserved = repository.create_case(name="M1 Title Only")
    legacy = repository.create_case(
        name="M1 Legacy Full",
        purpose="Existing full callers retain their response shape.",
        research_questions=["Does legacy creation remain compatible?"],
        source_policy={"approved_hosts": ["legacy.example.test"]},
    )
    legacy_again = repository.create_case(name="M1 Legacy Full")

    assert set(title_only) == {"id", "slug", "name", "purpose", "research_questions", "source_policy", "created_at"}
    assert title_only["name"] == "M1 Title Only"
    assert title_only["purpose"] == ""
    assert title_only["research_questions"] == []
    assert title_only["source_policy"] == {}
    assert filled["id"] == title_only["id"]
    assert filled["purpose"] == "A later validated manifest fills only default metadata."
    assert preserved == filled
    assert legacy_again == legacy


def test_thread_hierarchy_relations_and_cross_case_ownership_are_rejected(m1_context):
    service = m1_context.service
    primary = _thread(service, m1_context.primary["id"], title="Primary")
    child = service.create_thread(
        case_id=m1_context.primary["id"],
        title="Child",
        inquiry="What is the child question?",
        actor="m1-test",
        parent_thread_id=primary["id"],
    )["thread"]
    other = _thread(service, m1_context.other["id"], title="Other")
    other_section = service.create_section(case_id=m1_context.other["id"], title="Other section")

    with pytest.raises(ValueError, match="Parent Thread"):
        service.create_thread(
            case_id=m1_context.primary["id"],
            inquiry="Invalid cross-Case parent.",
            actor="m1-test",
            parent_thread_id=other["id"],
        )
    with pytest.raises(ValueError, match="Section"):
        service.update_thread(primary["id"], section_id=other_section["id"])
    with pytest.raises(InvestigationConflictError, match="cycle"):
        service.update_thread(primary["id"], parent_thread_id=child["id"])
    with pytest.raises(ValueError, match="same Case"):
        service.create_thread_relation(
            source_thread_id=primary["id"],
            target_thread_id=other["id"],
            relation_type="depends_on",
            rationale="Cross-Case relationships are not M1 records.",
            actor="m1-test",
        )

    relation, created = service.create_thread_relation(
        source_thread_id=primary["id"],
        target_thread_id=child["id"],
        relation_type="continuation_of",
        rationale="The child narrows the parent inquiry.",
        actor="m1-test",
    )
    repeated, repeated_created = service.create_thread_relation(
        source_thread_id=primary["id"],
        target_thread_id=child["id"],
        relation_type="continuation_of",
        rationale="The child narrows the parent inquiry.",
        actor="m1-test",
    )
    retired, retired_created = service.retire_thread_relation(
        relation["id"], actor="m1-test", reason="The navigation changed."
    )

    assert created is True
    assert repeated_created is False
    assert repeated["id"] == relation["id"]
    assert retired_created is True
    assert retired["retired_at"] is not None


def test_concurrent_reciprocal_parent_updates_are_serialized_and_never_commit_a_cycle(m1_context):
    """Use independent transactions to prove the hierarchy advisory lock, not deadlock recovery.

    Both workers reach the actual PostgreSQL advisory-lock call before either
    can lock a Thread row.  Therefore one update can commit, the second must
    resume, observe it, and fail the normal cycle validation rather than being
    rescued by PostgreSQL's deadlock detector.
    """

    class CoordinatedInvestigationService(type(m1_context.service)):
        def __init__(self, database, repository, barrier):
            super().__init__(database, repository)
            self._barrier = barrier

        def _lock_thread_tree(self, session, case_id):
            self._barrier.wait(timeout=5)
            return super()._lock_thread_tree(session, case_id)

    service = m1_context.service
    first = _thread(service, m1_context.primary["id"], title="Concurrent first")
    second = _thread(service, m1_context.primary["id"], title="Concurrent second")
    database_url = m1_context.database.engine.url.render_as_string(hide_password=False)
    barrier = Barrier(2)
    first_database = Database(database_url)
    second_database = Database(database_url)
    first_service = CoordinatedInvestigationService(
        first_database,
        Repository(first_database),
        barrier,
    )
    second_service = CoordinatedInvestigationService(
        second_database,
        Repository(second_database),
        barrier,
    )

    def apply(service_instance, thread_id, parent_thread_id):
        try:
            return ("updated", service_instance.update_thread(thread_id, parent_thread_id=parent_thread_id))
        except Exception as error:  # The assertions below make failure mode explicit.
            return ("error", error)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = (
                executor.submit(apply, first_service, first["id"], second["id"]),
                executor.submit(apply, second_service, second["id"], first["id"]),
            )
            outcomes = [future.result(timeout=15) for future in futures]
    finally:
        first_database.engine.dispose()
        second_database.engine.dispose()

    kinds = [kind for kind, _value in outcomes]
    errors = [value for kind, value in outcomes if kind == "error"]
    assert kinds.count("updated") == 1
    assert len(errors) == 1
    assert isinstance(errors[0], InvestigationConflictError)
    assert "cycle" in str(errors[0]).lower()
    assert not any(isinstance(error, OperationalError) for error in errors)

    persisted = {thread_id: service.get_thread(thread_id) for thread_id in (first["id"], second["id"])}
    assert sum(item["parent_thread_id"] is not None for item in persisted.values()) == 1
    for start_id in persisted:
        seen = set()
        current_id = start_id
        while current_id is not None:
            assert current_id not in seen
            seen.add(current_id)
            current_id = service.get_thread(current_id)["parent_thread_id"]


def test_current_reads_are_versioned_immutable_and_reject_cross_case_refs(m1_context):
    service = m1_context.service
    thread = _thread(service, m1_context.primary["id"])
    first = _read(service, thread["id"], page_id=m1_context.primary_evidence.page.id)
    first_snapshot = deepcopy(first)

    with pytest.raises(InvestigationConflictError, match="stale"):
        _read(service, thread["id"], expected_revision_number=0, page_id=m1_context.primary_evidence.page.id)
    with pytest.raises(ValueError, match="Thread Case"):
        _read(service, thread["id"], expected_revision_number=1, page_id=m1_context.other_evidence.page.id)
    assert service.list_current_reads(thread["id"]) == [first_snapshot]

    second = _read(service, thread["id"], expected_revision_number=1, finding_id=m1_context.primary_evidence.finding.id)
    detail = service.get_thread(thread["id"])

    assert first["revision_number"] == 1
    assert second["revision_number"] == 2
    assert detail["current_reads"][0]["id"] == second["id"]
    assert detail["current_reads"][1] == first_snapshot
    assert first["references"][0]["lightbox_url"].endswith(m1_context.primary_evidence.page.id)

    with m1_context.database.session() as session:
        finding = session.get(Finding, m1_context.primary_evidence.finding.id)
        finding.content = finding.content + "\nA later cache update.\n"
        session.flush()
    drifted = service.get_thread(thread["id"])["current_reads"][0]["references"][0]
    assert drifted["target_type"] == "finding"
    assert drifted["target_changed"] is True

    with m1_context.database.session() as session:
        reads = session.scalars(
            select(ThreadCurrentRead)
            .where(ThreadCurrentRead.thread_id == thread["id"])
            .order_by(ThreadCurrentRead.revision_number)
        ).all()
    assert [read.revision_number for read in reads] == [1, 2]


def test_waiting_is_a_thread_condition_not_a_job_state(m1_context):
    service = m1_context.service
    thread = _thread(service, m1_context.primary["id"])

    with pytest.raises(ValueError, match="Requested input"):
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="active",
            new_state="waiting",
            reason="A decision is needed.",
            actor="m1-test",
        )
    waiting = service.transition_thread_state(
        thread_id=thread["id"],
        expected_state="active",
        new_state="waiting",
        reason="A focused decision is needed.",
        actor="m1-test",
        requested_input="Decide whether the bounded evidence is sufficient.",
        decline_consequence="The Thread remains unresolved.",
        recommendation="Inspect the Page before deciding.",
    )
    job = JobQueue(m1_context.database).enqueue(
        kind="m1-fixture-job",
        case_id=m1_context.primary["id"],
        source_id=None,
        idempotency_key="m1-waiting-is-not-a-job",
        payload={"thread_id": thread["id"]},
    )

    assert waiting["thread"]["state"] == "waiting"
    assert waiting["state_change"]["requested_input"]
    assert job["state"] == "queued"
    assert service.get_thread(thread["id"])["state"] == "waiting"


def test_full_thread_transition_matrix_and_stale_expected_state_are_enforced(m1_context):
    service = m1_context.service
    thread = _thread(service, m1_context.primary["id"], title="Transition matrix")

    with pytest.raises(InvestigationConflictError, match="stale"):
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="waiting",
            new_state="dead",
            reason="This request is deliberately stale.",
            actor="m1-test",
        )
    with pytest.raises(InvestigationConflictError, match="Unsupported"):
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="active",
            new_state="active",
            reason="A same-state transition is not history.",
            actor="m1-test",
        )
    with pytest.raises(ValueError, match="Resolution acceptance"):
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="active",
            new_state="resolved",
            reason="Resolved is reserved for an accepted Resolution.",
            actor="m1-test",
        )

    waiting = service.transition_thread_state(
        thread_id=thread["id"],
        expected_state="active",
        new_state="waiting",
        reason="A bounded decision is needed.",
        actor="m1-test",
        requested_input="Choose whether to inspect the exact Page.",
        decline_consequence="The Thread remains unresolved.",
    )
    active = service.transition_thread_state(
        thread_id=thread["id"],
        expected_state="waiting",
        new_state="active",
        reason="The requested decision arrived.",
        actor="m1-test",
    )
    dead = service.transition_thread_state(
        thread_id=thread["id"],
        expected_state="active",
        new_state="dead",
        reason="The bounded question is no longer useful.",
        actor="m1-test",
    )
    with pytest.raises(InvestigationConflictError, match="Unsupported"):
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="dead",
            new_state="active",
            reason="Only explicit reopen can leave Dead.",
            actor="m1-test",
        )
    reopened = service.reopen_thread(
        thread_id=thread["id"],
        expected_state="dead",
        reason="New bounded material makes the inquiry useful again.",
        actor="m1-test",
    )

    waiting_to_dead = _thread(service, m1_context.primary["id"], title="Waiting to dead")
    service.transition_thread_state(
        thread_id=waiting_to_dead["id"],
        expected_state="active",
        new_state="waiting",
        reason="A choice is needed.",
        actor="m1-test",
        requested_input="Provide the missing record.",
        decline_consequence="The question cannot continue.",
    )
    waiting_dead = service.transition_thread_state(
        thread_id=waiting_to_dead["id"],
        expected_state="waiting",
        new_state="dead",
        reason="The requested record will not be provided.",
        actor="m1-test",
    )

    assert [item["thread"]["state"] for item in (waiting, active, dead, reopened)] == [
        "waiting",
        "active",
        "dead",
        "active",
    ]
    assert waiting_dead["thread"]["state"] == "dead"
    assert [change["new_state"] for change in service.get_thread(thread["id"])["state_history"]] == [
        "active",
        "waiting",
        "active",
        "dead",
        "active",
    ]


def test_section_deletion_unassigns_threads_without_deleting_them(m1_context):
    service = m1_context.service
    section = service.create_section(
        case_id=m1_context.primary["id"], title="Temporary organization", display_order=3
    )
    threads = [
        service.create_thread(
            case_id=m1_context.primary["id"],
            title=f"Section member {index}",
            inquiry=f"What does Section member {index} cover?",
            actor="m1-test",
            section_id=section["id"],
        )["thread"]
        for index in range(2)
    ]

    service.delete_section(section["id"])

    assert service.list_sections(m1_context.primary["id"]) == []
    assert [service.get_thread(thread["id"])["section_id"] for thread in threads] == [None, None]
    assert [service.get_thread(thread["id"])["state"] for thread in threads] == ["active", "active"]


def test_relation_and_contribution_repeat_conflicts_retirement_and_withdrawal_replacements(m1_context):
    service = m1_context.service
    source = _thread(service, m1_context.primary["id"], title="Relation source")
    target = _thread(service, m1_context.primary["id"], title="Relation target")
    relation, created = service.create_thread_relation(
        source_thread_id=source["id"],
        target_thread_id=target["id"],
        relation_type="depends_on",
        rationale="The source needs the target's bounded answer.",
        actor="m1-test",
    )
    repeated, repeated_created = service.create_thread_relation(
        source_thread_id=source["id"],
        target_thread_id=target["id"],
        relation_type="depends_on",
        rationale="The source needs the target's bounded answer.",
        actor="m1-test",
    )
    with pytest.raises(InvestigationConflictError, match="different details"):
        service.create_thread_relation(
            source_thread_id=source["id"],
            target_thread_id=target["id"],
            relation_type="depends_on",
            rationale="A conflicting duplicate must not rewrite history.",
            actor="m1-test",
        )
    service.retire_thread_relation(relation["id"], actor="m1-test", reason="The navigation changed.")
    replacement, replacement_created = service.create_thread_relation(
        source_thread_id=source["id"],
        target_thread_id=target["id"],
        relation_type="depends_on",
        rationale="A new active relation has an updated rationale.",
        actor="m1-test",
    )

    read = _read(service, source["id"], page_id=m1_context.primary_evidence.page.id)
    resolution = service.accept_resolution(
        thread_id=source["id"],
        expected_state="active",
        basis_current_read_id=read["id"],
        statement="The bounded Page resolves the source Thread.",
        stop_reason="The fixture supports a bounded Resolution.",
        accepted_by="m1-test",
    )["resolution"]
    contribution, contribution_created = service.add_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        thread_id=source["id"],
        resolution_id=resolution["id"],
        contribution_note="The first attributed contribution.",
        created_by="m1-test",
    )
    repeated_contribution, repeated_contribution_created = service.add_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        thread_id=source["id"],
        resolution_id=resolution["id"],
        contribution_note="The first attributed contribution.",
        created_by="m1-test",
    )
    with pytest.raises(InvestigationConflictError, match="different details"):
        service.add_finding_contribution(
            finding_id=m1_context.primary_evidence.finding.id,
            thread_id=source["id"],
            resolution_id=resolution["id"],
            contribution_note="Conflicting lineage must not overwrite the original.",
            created_by="m1-test",
        )
    service.withdraw_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        contribution_id=contribution["id"],
        actor="m1-test",
        reason="The first sidecar assertion is superseded for this test.",
    )
    contribution_replacement, contribution_replacement_created = service.add_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        thread_id=source["id"],
        resolution_id=resolution["id"],
        contribution_note="Replacement active lineage after withdrawal.",
        created_by="m1-test",
    )

    assert created is True
    assert repeated_created is False
    assert repeated["id"] == relation["id"]
    assert replacement_created is True
    assert replacement["id"] != relation["id"]
    assert contribution_created is True
    assert repeated_contribution_created is False
    assert repeated_contribution["id"] == contribution["id"]
    assert contribution_replacement_created is True
    assert contribution_replacement["id"] != contribution["id"]


def test_pull_and_watch_activity_do_not_change_first_class_thread_state(m1_context):
    service = m1_context.service
    thread = _thread(service, m1_context.primary["id"], title="Independent legacy activity")
    with m1_context.database.session() as session:
        capture = Capture(
            id="capture_m1_legacy_activity",
            case_id=m1_context.primary["id"],
            source_id=m1_context.primary_evidence.source.id,
            url="https://primary.example.test/legacy-activity.pdf",
            collector="m1-test",
            outcome="succeeded",
        )
        document = Document(
            id="document_m1_legacy_activity",
            case_id=m1_context.primary["id"],
            source_id=m1_context.primary_evidence.source.id,
            capture_id=capture.id,
            asset_sha256=m1_context.primary_evidence.asset.sha256,
            title="Legacy activity evidence",
        )
        page = Page(
            id="page_m1_legacy_activity",
            document_id=document.id,
            page_number=1,
            source_label="1",
            text="Legacy activity watch evidence.",
            native_text="Legacy activity watch evidence.",
            search_text_source="native",
            quality_status="native_searchable",
            char_count=31,
        )
        passage = Passage(
            id="passage_m1_legacy_activity",
            page_id=page.id,
            document_id=document.id,
            case_id=m1_context.primary["id"],
            ordinal=1,
            text=page.text,
        )
        session.add_all((capture, document, page, passage))
    corkboard = CorkboardService(m1_context.database, m1_context.repository)
    board = corkboard.create_corkboard(
        case_id=m1_context.primary["id"],
        name="Legacy activity control",
        purpose="Exercise Pull and Watch receipts without touching an M1 Thread.",
    )
    first_card = corkboard.pin_card(
        corkboard_id=board["id"], page_id=m1_context.primary_evidence.page.id, note="First Page"
    )
    second_card = corkboard.pin_card(
        corkboard_id=board["id"], page_id=page.id, note="Second Page"
    )
    edge = corkboard.connect_cards(
        corkboard_id=board["id"],
        source_card_id=first_card["id"],
        target_card_id=second_card["id"],
        relationship="Legacy Pull and Watch activity remains operational history.",
    )
    pull = corkboard.pull_thread(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        question="Does the legacy activity change the M1 Thread?",
        queries=["Legacy activity"],
    )
    watch = corkboard.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Watch this legacy edge only.",
        queries=["Legacy activity"],
    )
    runs = corkboard.run_thread_watches_for_document(
        case_id=m1_context.primary["id"],
        document_id=document.id,
    )

    detail = service.get_thread(thread["id"])
    assert pull["status"] == "completed"
    assert pull["result_page_ids"] == [page.id]
    assert watch["enabled"] is True
    assert len(runs["watch_runs"]) == 1
    assert runs["watch_runs"][0]["outcome"] == "candidate_evidence"
    assert detail["state"] == "active"
    assert [change["new_state"] for change in detail["state_history"]] == ["active"]


def test_resolution_reopen_supersession_and_finding_lineage_preserve_history(m1_context, tmp_path):
    service = m1_context.service
    canonical_file = tmp_path / "canonical-finding.md"
    canonical_file.write_text("# Canonical finding\n\nPreserve these bytes.\n", encoding="utf-8")
    with m1_context.database.session() as session:
        finding = session.get(Finding, m1_context.primary_evidence.finding.id)
        finding.path = canonical_file.name
        finding.content = canonical_file.read_text(encoding="utf-8")
        session.flush()

    thread = _thread(service, m1_context.primary["id"], title="Resolution thread")
    first_read = _read(service, thread["id"], page_id=m1_context.primary_evidence.page.id)
    first_resolution = service.accept_resolution(
        thread_id=thread["id"],
        expected_state="active",
        basis_current_read_id=first_read["id"],
        statement="The exact Page supports the bounded answer.",
        remaining_uncertainty="Only one fixture Page is in scope.",
        stop_reason="The narrow question is answered by the cited evidence.",
        accepted_by="m1-test",
    )["resolution"]
    contribution, created = service.add_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        thread_id=thread["id"],
        resolution_id=first_resolution["id"],
        contribution_note="The Resolution supplies the bounded answer.",
        display_order=0,
        created_by="m1-test",
    )
    original_finding_bytes = canonical_file.read_bytes()
    with m1_context.database.session() as session:
        original_finding_content = session.get(Finding, m1_context.primary_evidence.finding.id).content

    with pytest.raises(InvestigationConflictError, match="Reopen"):
        _read(service, thread["id"], expected_revision_number=1, page_id=m1_context.primary_evidence.page.id)
    reopened = service.reopen_thread(
        thread_id=thread["id"],
        expected_state="resolved",
        reason="A second bounded read is needed.",
        actor="m1-test",
    )
    second_read = _read(
        service,
        thread["id"],
        expected_revision_number=1,
        page_id=m1_context.primary_evidence.page.id,
    )
    with pytest.raises(InvestigationConflictError, match="immediately prior"):
        service.accept_resolution(
            thread_id=thread["id"],
            expected_state="active",
            basis_current_read_id=second_read["id"],
            statement="Invalid no-supersession Resolution.",
            stop_reason="Invalid test.",
            accepted_by="m1-test",
        )
    second_resolution = service.accept_resolution(
        thread_id=thread["id"],
        expected_state="active",
        basis_current_read_id=second_read["id"],
        statement="The later Current Read retains the bounded answer.",
        stop_reason="The narrow question remains answered.",
        accepted_by="m1-test",
        supersedes_resolution_id=first_resolution["id"],
        supersession_reason="The later Current Read is the current basis.",
    )["resolution"]
    withdrawn, withdrawn_created = service.withdraw_finding_contribution(
        finding_id=m1_context.primary_evidence.finding.id,
        contribution_id=contribution["id"],
        actor="m1-test",
        reason="The lineage is intentionally retired for this fixture.",
    )
    lineage = service.get_finding_contributions(m1_context.primary_evidence.finding.id)
    detail = service.get_thread(thread["id"])

    assert created is True
    assert reopened["thread"]["state"] == "active"
    assert second_resolution["revision_number"] == 2
    assert second_resolution["supersedes_resolution_id"] == first_resolution["id"]
    assert [item["revision_number"] for item in detail["resolutions"]] == [2, 1]
    assert [item["revision_number"] for item in detail["current_reads"]] == [2, 1]
    assert [item["new_state"] for item in detail["state_history"]] == [
        "active", "resolved", "active", "resolved"
    ]
    assert withdrawn_created is True
    assert withdrawn["withdrawn_at"] is not None
    assert lineage["contributions"][0]["id"] == contribution["id"]
    assert canonical_file.read_bytes() == original_finding_bytes
    with m1_context.database.session() as session:
        assert session.get(Finding, m1_context.primary_evidence.finding.id).content == original_finding_content
        persisted = session.get(FindingContribution, contribution["id"])
        assert persisted.withdrawn_at is not None
        states = session.scalars(
            select(ThreadStateChange).where(ThreadStateChange.thread_id == thread["id"])
        ).all()
    assert len(states) == 4


def test_resolution_rejects_nonlatest_and_unreferenced_current_reads(m1_context):
    service = m1_context.service
    nonlatest = _thread(service, m1_context.primary["id"], title="Nonlatest Resolution basis")
    first = _read(service, nonlatest["id"], page_id=m1_context.primary_evidence.page.id)
    _read(
        service,
        nonlatest["id"],
        expected_revision_number=1,
        page_id=m1_context.primary_evidence.page.id,
    )
    with pytest.raises(InvestigationConflictError, match="latest Current Read"):
        service.accept_resolution(
            thread_id=nonlatest["id"],
            expected_state="active",
            basis_current_read_id=first["id"],
            statement="A stale Current Read must not be accepted.",
            stop_reason="This is an expected rejection.",
            accepted_by="m1-test",
        )

    unreferenced = _thread(service, m1_context.primary["id"], title="Unreferenced Resolution basis")
    no_refs = _read(service, unreferenced["id"])
    with pytest.raises(InvestigationConflictError, match="requires at least one Current Read reference"):
        service.accept_resolution(
            thread_id=unreferenced["id"],
            expected_state="active",
            basis_current_read_id=no_refs["id"],
            statement="An unreferenced Current Read is not an M1 Resolution basis.",
            stop_reason="This is an expected rejection.",
            accepted_by="m1-test",
        )


def test_case_brief_ordering_and_fixed_limits_are_deterministic(m1_context):
    service = m1_context.service
    base = datetime(2026, 8, 20, tzinfo=timezone.utc)
    active_threads = []
    for index in range(11):
        thread = _thread(service, m1_context.primary["id"], title=f"Active {index:02d}")
        current_read = _read(service, thread["id"], page_id=m1_context.primary_evidence.page.id)
        active_threads.append((thread, current_read))
    waiting_threads = []
    for index in range(11):
        thread = _thread(service, m1_context.primary["id"], title=f"Waiting {index:02d}")
        service.transition_thread_state(
            thread_id=thread["id"],
            expected_state="active",
            new_state="waiting",
            reason=f"Waiting reason {index:02d}.",
            actor="m1-test",
            requested_input=f"Decision {index:02d}.",
            decline_consequence=f"Consequence {index:02d}.",
        )
        waiting_threads.append(thread)

    with m1_context.database.session() as session:
        for index, (thread, current_read) in enumerate(active_threads):
            persisted_thread = session.get(Thread, thread["id"])
            persisted_read = session.get(ThreadCurrentRead, current_read["id"])
            moment = base + timedelta(minutes=index)
            persisted_thread.updated_at = moment
            persisted_read.created_at = moment
        for index, thread in enumerate(waiting_threads):
            session.get(Thread, thread["id"]).updated_at = base + timedelta(minutes=index)
        findings = []
        for index in range(11):
            finding = Finding(
                id=f"finding_m1_brief_{index:02d}",
                case_id=m1_context.primary["id"],
                title=f"Brief Finding {index:02d}",
                question="What does the deterministic Brief ordering show?",
                status="verified",
                current_assessment=f"Assessment {index:02d}.",
                content=f"# Brief Finding {index:02d}\n",
                path=f"cases/m1-primary/findings/finding_m1_brief_{index:02d}.md",
                citations=[{"page_id": m1_context.primary_evidence.page.id, "supports": "Fixture Page."}],
                counterevidence=[],
                coverage_limitations="Fixture-only coverage.",
                authoring_agent="m1-test",
                created_at=base,
                updated_at=base + timedelta(minutes=index),
            )
            findings.append(finding)
        session.add_all(findings)

    for index, finding in enumerate(findings):
        service.add_finding_contribution(
            finding_id=finding.id,
            thread_id=active_threads[0][0]["id"],
            contribution_note=f"Brief lineage {index:02d}.",
            display_order=index,
            created_by="m1-test",
        )

    brief = service.get_case_brief(m1_context.primary["id"])

    assert [item["title"] for item in brief["current_picture"]] == [
        f"Active {index:02d}" for index in range(10, 5, -1)
    ]
    assert [item["title"] for item in brief["most_active_threads"]] == [
        f"Active {index:02d}" for index in range(10, 0, -1)
    ]
    assert [item["title"] for item in brief["needs_you"]] == [
        f"Waiting {index:02d}" for index in range(10, 0, -1)
    ]
    assert [item["title"] for item in brief["important_findings"]] == [
        f"Brief Finding {index:02d}" for index in range(10, 0, -1)
    ]
    assert [len(brief[key]) for key in ("current_picture", "most_active_threads", "needs_you", "important_findings")] == [
        5,
        10,
        10,
        10,
    ]


def test_cross_case_current_read_finding_contribution_and_resolution_links_fail(m1_context):
    service = m1_context.service
    primary_thread = _thread(service, m1_context.primary["id"], title="Primary contribution thread")
    other_thread = _thread(service, m1_context.other["id"], title="Other resolution thread")

    with pytest.raises(ValueError, match="Thread Case"):
        _read(service, primary_thread["id"], finding_id=m1_context.other_evidence.finding.id)
    with pytest.raises(ValueError, match="same Case"):
        service.add_finding_contribution(
            finding_id=m1_context.other_evidence.finding.id,
            thread_id=primary_thread["id"],
            contribution_note="Cross-Case contribution.",
            created_by="m1-test",
        )

    other_read = _read(service, other_thread["id"], page_id=m1_context.other_evidence.page.id)
    other_resolution = service.accept_resolution(
        thread_id=other_thread["id"],
        expected_state="active",
        basis_current_read_id=other_read["id"],
        statement="Other Case Resolution.",
        stop_reason="Fixture scope is complete.",
        accepted_by="m1-test",
    )["resolution"]
    with pytest.raises(ValueError, match="contributing Thread"):
        service.add_finding_contribution(
            finding_id=m1_context.primary_evidence.finding.id,
            thread_id=primary_thread["id"],
            resolution_id=other_resolution["id"],
            contribution_note="An unrelated Resolution cannot be linked.",
            created_by="m1-test",
        )
