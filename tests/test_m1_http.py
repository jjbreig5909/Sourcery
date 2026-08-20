import hashlib

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from m1_fixture import (
    FDA_ASSET_SHA256,
    FDA_DOCUMENT_ID,
    FDA_PAGE_ID,
    FEDERAL_REGISTER_FINDING_ID,
    FEDERAL_REGISTER_LEGACY_RECEIPT_IDS,
    FTC_ASSET_SHA256,
    FTC_DOCUMENT_ID,
    FTC_PAGE_ID,
    build_m1_context,
    seed_federal_register_control,
)
from sourcery.jobs import JobQueue
from sourcery.models import (
    CaseSection,
    CollectionProposal,
    Corkboard,
    CorkboardEdge,
    EdgeRevisionDecision,
    EdgeRevisionProposal,
    Finding,
    FindingContribution,
    FindingRecheckDecision,
    FindingRecheckProposal,
    Job,
    ProcessingRun,
    Resolution,
    SourceFeed,
    SourceScoutWatch,
    Thread,
    ThreadCurrentRead,
    ThreadCurrentReadRef,
    ThreadPull,
    ThreadRelation,
    ThreadStateChange,
    ThreadWatch,
    ThreadWatchRun,
)
from sourcery.web import create_app


def _client(context, tmp_path):
    return TestClient(
        create_app(
            context.repository,
            raw_dir=tmp_path,
            operations=JobQueue(context.database),
            investigation_service=context.service,
        )
    )


def _legacy_receipt_snapshot(database):
    ids = FEDERAL_REGISTER_LEGACY_RECEIPT_IDS
    models = {
        "processing_run": ProcessingRun,
        "corkboard": Corkboard,
        "edge": CorkboardEdge,
        "edge_proposal": EdgeRevisionProposal,
        "edge_decision": EdgeRevisionDecision,
        "thread_pull": ThreadPull,
        "thread_watch": ThreadWatch,
        "thread_watch_run": ThreadWatchRun,
        "source_feed": SourceFeed,
        "scout_watch": SourceScoutWatch,
        "collection_proposal": CollectionProposal,
        "job": Job,
        "finding_recheck_proposal": FindingRecheckProposal,
        "finding_recheck_decision": FindingRecheckDecision,
    }
    with database.session() as session:
        snapshots = {}
        for key, model in models.items():
            record = session.get(model, ids[key])
            assert record is not None
            snapshots[key] = {
                column.name: getattr(record, column.name)
                for column in model.__table__.columns
            }
        return snapshots


def test_http_title_only_case_creation_uses_v2_title_without_breaking_legacy_repository(database, tmp_path):
    context = build_m1_context(database)
    client = _client(context, tmp_path)

    created = client.post("/api/cases", json={"title": "M1 HTTP Title Only"})
    case_id = created.json()["case"]["id"]
    filled = client.post(
        "/api/cases",
        json={
            "title": "M1 HTTP Title Only",
            "purpose": "A later full legacy-compatible request fills defaults.",
            "research_questions": ["Does title-only creation remain compatible?"],
            "source_policy": {"approved_hosts": ["http.example.test"]},
        },
    )
    conflict = client.post(
        "/api/cases",
        json={"title": "M1 HTTP Title Only", "purpose": "Conflicting non-empty metadata."},
    )
    spelling_collision = client.post("/api/cases", json={"title": "M1-HTTP Title Only"})
    brief = client.get(f"/api/cases/{case_id}/brief")
    legacy = context.repository.get_case(case_id)

    assert created.status_code == 201
    assert created.json()["case"]["title"] == "M1 HTTP Title Only"
    assert "name" not in created.json()["case"]
    assert filled.status_code == 200
    assert filled.json()["case"]["id"] == case_id
    assert filled.json()["case"]["purpose"].startswith("A later full")
    assert conflict.status_code == 409
    assert spelling_collision.status_code == 409
    assert brief.status_code == 200
    assert brief.json()["brief"]["current_picture"] == []
    assert legacy["name"] == "M1 HTTP Title Only"
    assert legacy["research_questions"] == ["Does title-only creation remain compatible?"]
    assert context.service.list_threads(case_id) == []


def test_federal_register_m1_http_flow_preserves_existing_evidence_and_finding(database, tmp_path):
    context = seed_federal_register_control(database)
    client = _client(context, tmp_path)
    before_case = context.repository.get_case(context.case_id)
    before_coverage = context.repository.get_case_coverage(context.case_id)
    before_pages = {page_id: context.repository.get_page(page_id) for page_id in (FDA_PAGE_ID, FTC_PAGE_ID)}
    before_searches = {
        "fda": context.repository.search_exact(
            case_id=context.case_id,
            phrase="lifecycle and marketing-submission recommendations",
            limit=5,
        ),
        "ftc": context.repository.search_exact(
            case_id=context.case_id,
            phrase="competent and reliable evidence for automated accessibility compliance claims",
            limit=5,
        ),
    }
    before_legacy_receipts = _legacy_receipt_snapshot(database)
    before_hash = hashlib.sha256(context.finding_path.read_bytes()).hexdigest()
    with database.session() as session:
        finding = session.get(Finding, FEDERAL_REGISTER_FINDING_ID)
        before_finding = {
            "content": finding.content,
            "path": finding.path,
            "status": finding.status,
            "citations": finding.citations,
            "updated_at": finding.updated_at,
        }
        before_jobs = session.scalar(select(func.count()).select_from(Job).where(Job.case_id == context.case_id))
        m1_counts = {
            model.__tablename__: session.scalar(select(func.count()).select_from(model))
            for model in (
                CaseSection,
                Thread,
                ThreadRelation,
                ThreadCurrentRead,
                ThreadCurrentReadRef,
                ThreadStateChange,
                Resolution,
                FindingContribution,
            )
        }

    assert m1_counts == {
        "case_sections": 0,
        "threads": 0,
        "thread_relations": 0,
        "thread_current_reads": 0,
        "thread_current_read_refs": 0,
        "thread_state_changes": 0,
        "resolutions": 0,
        "finding_contributions": 0,
    }
    assert [result["page_id"] for result in before_searches["fda"]] == [FDA_PAGE_ID]
    assert [result["page_id"] for result in before_searches["ftc"]] == [FTC_PAGE_ID]
    assert (
        before_pages[FDA_PAGE_ID]["document_id"],
        before_pages[FDA_PAGE_ID]["asset_sha256"],
        before_pages[FDA_PAGE_ID]["source_label"],
    ) == (FDA_DOCUMENT_ID, FDA_ASSET_SHA256, "1")
    assert (
        before_pages[FTC_PAGE_ID]["document_id"],
        before_pages[FTC_PAGE_ID]["asset_sha256"],
        before_pages[FTC_PAGE_ID]["source_label"],
    ) == (FTC_DOCUMENT_ID, FTC_ASSET_SHA256, "3")

    case_response = client.get(f"/api/cases/{context.case_id}")
    form_response = client.get("/cases/new")
    section_response = client.post(
        f"/api/cases/{context.case_id}/sections",
        json={"title": "AI risk responses", "display_order": 0},
    )
    section_id = section_response.json()["section"]["id"]
    thread_response = client.post(
        f"/api/cases/{context.case_id}/threads",
        json={
            "title": "Opening-week federal AI risk responses",
            "inquiry": "How were federal agencies addressing AI-related risks in the opening weeks of 2025?",
            "actor": "m1-federal-register-test",
            "section_id": section_id,
        },
    )
    thread_id = thread_response.json()["thread"]["id"]
    read_response = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": 0,
            "assessment": (
                "The bounded record shows complementary regulatory modes: FDA lifecycle and "
                "marketing-submission guidance and FTC action against unsupported automated-compliance claims."
            ),
            "uncertainty_summary": "This is not a complete classification of every agency or AI action in the corpus.",
            "next_move": "Inspect the two exact cited Pages and decide whether the bounded question is resolved.",
            "change_reason": "Initial bounded Federal Register synthesis.",
            "authoring_actor": "m1-federal-register-test",
            "references": [
                {"page_id": FDA_PAGE_ID, "note": "FDA guidance example.", "display_order": 0},
                {"page_id": FTC_PAGE_ID, "note": "FTC enforcement example.", "display_order": 1},
            ],
        },
    )
    current_read = read_response.json()["current_read"]
    waiting = client.post(
        f"/api/threads/{thread_id}/state-changes",
        json={
            "expected_state": "active",
            "new_state": "waiting",
            "reason": "A human should decide whether the exact examples resolve the narrow question.",
            "actor": "m1-federal-register-test",
            "requested_input": "Decide whether the two cited Pages are sufficient for this bounded answer.",
            "decline_consequence": "The Thread remains unresolved and retains its Current Read.",
            "recommendation": "Inspect both Lightbox receipts first.",
        },
    )
    active = client.post(
        f"/api/threads/{thread_id}/state-changes",
        json={
            "expected_state": "waiting",
            "new_state": "active",
            "reason": "The requested decision was supplied for this fixture.",
            "actor": "m1-federal-register-test",
        },
    )
    resolution_response = client.post(
        f"/api/threads/{thread_id}/resolutions",
        json={
            "expected_state": "active",
            "basis_current_read_id": current_read["id"],
            "statement": (
                "FDA's prospective lifecycle guidance and the FTC's evidence-based enforcement action "
                "show complementary AI-risk regulatory modes in the opening week of 2025."
            ),
            "remaining_uncertainty": "The conclusion is limited to two exact primary-source examples.",
            "stop_reason": "The narrow question is answered by exact primary-source examples under existing coverage.",
            "accepted_by": "m1-federal-register-test",
        },
    )
    resolution = resolution_response.json()["resolution"]
    contribution_response = client.post(
        f"/api/findings/{context.finding_id}/contributions",
        json={
            "thread_id": thread_id,
            "resolution_id": resolution["id"],
            "contribution_note": "The explicit Thread Resolution supplies the bounded FDA/FTC distinction.",
            "created_by": "m1-federal-register-test",
        },
    )
    brief_response = client.get(f"/api/cases/{context.case_id}/brief")
    case_html = client.get(f"/cases/{context.case_id}")
    thread_html = client.get(f"/threads/{thread_id}")

    assert case_response.status_code == 200
    assert case_response.json()["case"]["title"] == "Federal Register — Opening 2025"
    assert form_response.status_code == 200
    assert section_response.status_code == 201
    assert thread_response.status_code == 201
    assert thread_response.json()["state_change"]["prior_state"] is None
    assert thread_response.json()["state_change"]["new_state"] == "active"
    assert read_response.status_code == 201
    assert [reference["page_id"] for reference in current_read["references"]] == [FDA_PAGE_ID, FTC_PAGE_ID]
    assert waiting.status_code == 201
    assert waiting.json()["thread"]["state"] == "waiting"
    assert active.status_code == 201
    assert active.json()["thread"]["state"] == "active"
    assert resolution_response.status_code == 201
    assert resolution_response.json()["thread"]["state"] == "resolved"
    assert contribution_response.status_code == 201
    assert case_html.status_code == 200
    assert thread_html.status_code == 200

    for expected_page_id, expected_asset in ((FDA_PAGE_ID, FDA_ASSET_SHA256), (FTC_PAGE_ID, FTC_ASSET_SHA256)):
        reference = next(item for item in current_read["references"] if item["page_id"] == expected_page_id)
        lightbox = client.get(reference["lightbox_url"])
        assert lightbox.status_code == 200
        assert expected_asset in lightbox.text
        assert before_pages[expected_page_id]["source_url"] in lightbox.text
        assert reference["lightbox_url"].endswith(expected_page_id)

    brief = brief_response.json()["brief"]
    assert brief_response.status_code == 200
    assert [item["id"] for item in brief["most_active_threads"]] == []
    assert [item["id"] for item in brief["needs_you"]] == []
    assert [item["id"] for item in brief["current_picture"]] == [thread_id]
    assert brief["important_findings"][0]["id"] == FEDERAL_REGISTER_FINDING_ID
    assert brief["important_findings"][0]["legacy_status"] == "verified"
    assert brief["coverage"]["absence_qualification"]

    reopen = client.post(
        f"/api/threads/{thread_id}/reopenings",
        json={
            "expected_state": "resolved",
            "reason": "A second Current Read makes the supersession history explicit.",
            "actor": "m1-federal-register-test",
        },
    )
    second_read_response = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": 1,
            "assessment": "The later Current Read preserves the same bounded FDA/FTC distinction.",
            "change_reason": "Record the later review before supersession.",
            "authoring_actor": "m1-federal-register-test",
            "references": [{"page_id": FDA_PAGE_ID, "note": "Original FDA example remains exact."}],
        },
    )
    second_read = second_read_response.json()["current_read"]
    second_resolution_response = client.post(
        f"/api/threads/{thread_id}/resolutions",
        json={
            "expected_state": "active",
            "basis_current_read_id": second_read["id"],
            "statement": "The later bounded review confirms the FDA/FTC distinction.",
            "stop_reason": "The narrow question remains answered under the same bounded scope.",
            "accepted_by": "m1-federal-register-test",
            "supersedes_resolution_id": resolution["id"],
            "supersession_reason": "A newer immutable Current Read is now the explicit basis.",
        },
    )
    detail_response = client.get(f"/api/threads/{thread_id}")

    assert reopen.status_code == 201
    assert second_read_response.status_code == 201
    assert second_resolution_response.status_code == 201
    detail = detail_response.json()["thread"]
    assert [item["revision_number"] for item in detail["current_reads"]] == [2, 1]
    assert [item["revision_number"] for item in detail["resolutions"]] == [2, 1]
    assert detail["resolutions"][0]["supersedes_resolution_id"] == resolution["id"]
    assert [item["new_state"] for item in detail["state_history"]] == [
        "active", "waiting", "active", "resolved", "active", "resolved"
    ]

    after_case = context.repository.get_case(context.case_id)
    after_coverage = context.repository.get_case_coverage(context.case_id)
    after_pages = {page_id: context.repository.get_page(page_id) for page_id in (FDA_PAGE_ID, FTC_PAGE_ID)}
    after_searches = {
        "fda": context.repository.search_exact(
            case_id=context.case_id,
            phrase="lifecycle and marketing-submission recommendations",
            limit=5,
        ),
        "ftc": context.repository.search_exact(
            case_id=context.case_id,
            phrase="competent and reliable evidence for automated accessibility compliance claims",
            limit=5,
        ),
    }
    after_legacy_receipts = _legacy_receipt_snapshot(database)
    with database.session() as session:
        finding = session.get(Finding, FEDERAL_REGISTER_FINDING_ID)
        after_finding = {
            "content": finding.content,
            "path": finding.path,
            "status": finding.status,
            "citations": finding.citations,
            "updated_at": finding.updated_at,
        }
        after_jobs = session.scalar(select(func.count()).select_from(Job).where(Job.case_id == context.case_id))
        explicit_threads = session.scalars(
            select(Thread).where(Thread.case_id == context.case_id).order_by(Thread.created_at, Thread.id)
        ).all()

    assert before_case == after_case
    assert before_coverage == after_coverage
    assert before_pages == after_pages
    assert before_searches == after_searches
    assert before_legacy_receipts == after_legacy_receipts
    assert hashlib.sha256(context.finding_path.read_bytes()).hexdigest() == before_hash == (
        "ea0fbdbfaa722b3d08554abfb3873919a12a69ed3e125a4f33d0dd73a325148a"
    )
    assert before_finding == after_finding
    assert before_jobs == after_jobs == 1
    assert [(thread.title, thread.inquiry) for thread in explicit_threads] == [
        (
            "Opening-week federal AI risk responses",
            "How were federal agencies addressing AI-related risks in the opening weeks of 2025?",
        )
    ]


def test_m1_http_maps_representative_validation_not_found_and_conflict_errors(database, tmp_path):
    context = build_m1_context(database)
    client = _client(context, tmp_path)
    created = client.post(
        f"/api/cases/{context.primary['id']}/threads",
        json={
            "title": "HTTP error mapping",
            "inquiry": "Which HTTP status represents each M1 failure class?",
            "actor": "m1-test",
        },
    )
    thread_id = created.json()["thread"]["id"]
    first_read = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": 0,
            "assessment": "The first bounded HTTP Current Read.",
            "change_reason": "Exercise stale-version mapping.",
            "authoring_actor": "m1-test",
            "references": [
                {"page_id": context.primary_evidence.page.id, "note": "Same-Case Page."}
            ],
        },
    )
    cross_case = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": 1,
            "assessment": "This cross-Case read must fail as a request error.",
            "change_reason": "Exercise ownership mapping.",
            "authoring_actor": "m1-test",
            "references": [
                {"page_id": context.other_evidence.page.id, "note": "Wrong Case Page."}
            ],
        },
    )
    stale = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": 0,
            "assessment": "This stale Current Read must conflict.",
            "change_reason": "Exercise stale-version mapping.",
            "authoring_actor": "m1-test",
            "references": [
                {"page_id": context.primary_evidence.page.id, "note": "Same-Case Page."}
            ],
        },
    )
    missing = client.get("/api/threads/thread_missing")
    malformed = client.post(
        f"/api/cases/{context.primary['id']}/threads",
        json={"inquiry": "The required actor is omitted."},
    )

    assert created.status_code == 201
    assert first_read.status_code == 201
    assert cross_case.status_code == 400
    assert stale.status_code == 409
    assert missing.status_code == 404
    assert malformed.status_code == 422
