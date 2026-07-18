import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from sourcery.corkboard import CorkboardService
from sourcery.edge_review import StaleProposalError, normalize_excerpt, style_for_status
from sourcery.models import CorkboardEdge, EdgeRevisionProposal, Finding
from test_corkboard import _case_with_pages


def _review_fixture(database):
    repository, case, page_id, other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(
        case_id=case["id"],
        name="Transitory framing",
        entity_type="concept",
    )
    board = service.create_corkboard(
        case_id=case["id"],
        name="Review",
        purpose="Review one edge",
    )
    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    edge = service.connect_cards(
        corkboard_id=board["id"],
        source_card_id=page_card["id"],
        target_card_id=entity_card["id"],
        relationship="Initial hypothesis",
    )
    return service, case, board, edge, page_id, other_page_id


def test_edge_state_helpers_and_existing_edge_version(database):
    _service, _case, _board, edge, _page_id, _other_page_id = _review_fixture(database)

    assert edge["version"] == 1
    assert edge["updated_at"] == edge["created_at"]
    assert style_for_status("evidenced") == "solid"
    assert normalize_excerpt("  supply\n chain   bottlenecks ") == "supply chain bottlenecks"


def test_database_rejects_an_invalid_edge_state_style_pair(database):
    _service, _case, _board, edge, _page_id, _other_page_id = _review_fixture(database)

    with database.session() as session:
        stored_edge = session.scalar(select(CorkboardEdge).where(CorkboardEdge.id == edge["id"]))
        stored_edge.status = "evidenced"
        stored_edge.style = "red_string"
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_edge_review_ledger_schema_exists(database):
    inspector = inspect(database.engine)

    assert {
        "edge_revision_proposals",
        "edge_evidence_refs",
        "edge_revision_decisions",
    }.issubset(set(inspector.get_table_names()))
    edge_columns = {column["name"] for column in inspector.get_columns("corkboard_edges")}
    assert {"version", "updated_at"}.issubset(edge_columns)
    edge_checks = {constraint["name"] for constraint in inspector.get_check_constraints("corkboard_edges")}
    assert "ck_corkboard_edges_state_style" in edge_checks


def test_proposal_records_exact_evidence_without_mutating_edge(database):
    service, _case, board, edge, page_id, _ = _review_fixture(database)

    proposal = service.propose_edge_revision(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        relationship="The report attributed inflation partly to transitory bottlenecks.",
        proposed_status="evidenced",
        rationale="The cited Page states the attribution directly.",
        inference="",
        evidence_refs=[{
            "page_id": page_id,
            "role": "supporting",
            "excerpt": "Bottlenecks and other largely transitory factors increased inflation.",
            "note": "Direct statement of the initial account.",
        }],
        authoring_agent="Codex",
        authoring_model="test-model",
    )
    review = service.get_edge_review(board["id"], edge["id"])
    board_snapshot = service.get_corkboard(board["id"])

    assert proposal["base_version"] == 1
    assert proposal["effective_status"] == "pending"
    assert proposal["authoring_agent"] == "Codex"
    assert proposal["evidence_refs"][0]["lightbox_url"].endswith(page_id)
    assert review["edge"]["status"] == "hypothesis"
    assert review["proposals"][0]["id"] == proposal["id"]
    assert board_snapshot["edges"][0]["review"]["proposals"][0]["id"] == proposal["id"]


def test_proposal_rejects_bad_excerpt_and_state_requirements_atomically(database):
    service, _case, board, edge, page_id, other_page_id = _review_fixture(database)

    with pytest.raises(ValueError, match="Evidence excerpt does not occur"):
        service.propose_edge_revision(
            corkboard_id=board["id"],
            edge_id=edge["id"],
            relationship="Overclaim",
            proposed_status="evidenced",
            rationale="Bad excerpt",
            inference="",
            evidence_refs=[{
                "page_id": page_id,
                "role": "supporting",
                "excerpt": "Words absent from the Page",
                "note": "Invalid",
            }],
            authoring_agent="Codex",
        )
    with pytest.raises(ValueError, match="Inferred edges require explicit inference"):
        service.propose_edge_revision(
            corkboard_id=board["id"],
            edge_id=edge["id"],
            relationship="Interpretation",
            proposed_status="inferred",
            rationale="Needs inference",
            inference="",
            evidence_refs=[{
                "page_id": other_page_id,
                "role": "supporting",
                "excerpt": "Housing services inflation remained elevated as goods markets balanced.",
                "note": "Later context",
            }],
            authoring_agent="Codex",
        )
    with database.session() as session:
        assert session.scalars(select(EdgeRevisionProposal)).all() == []


def test_lookup_entities_is_case_local_bounded_and_honest(database):
    service, case, _board, _edge, _page_id, _ = _review_fixture(database)

    result = service.lookup_entities(case["id"], "transitory", entity_type="concept", limit=99)

    assert result["lookup_scope"] == "curated_case_entities"
    assert result["limit"] == 20
    assert result["entities"][0]["name"] == "Transitory framing"


def _proposal(
    service,
    board,
    edge,
    page_id,
    *,
    relationship="The report attributed inflation partly to transitory bottlenecks.",
    proposed_status="evidenced",
    rationale="The cited Page states the attribution directly.",
    inference="",
    evidence_refs=None,
):
    if evidence_refs is None:
        evidence_refs = [{
            "page_id": page_id,
            "role": "supporting",
            "excerpt": "Bottlenecks and other largely transitory factors increased inflation.",
            "note": "Direct statement of the initial account.",
        }]
    return service.propose_edge_revision(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        relationship=relationship,
        proposed_status=proposed_status,
        rationale=rationale,
        inference=inference,
        evidence_refs=evidence_refs,
        authoring_agent="Codex",
        authoring_model="test-model",
    )


def test_reject_then_accept_records_history_without_touching_findings(database):
    service, _case, board, edge, page_id, _ = _review_fixture(database)
    with database.session() as session:
        findings_before = session.scalar(select(func.count()).select_from(Finding))
    weak = _proposal(
        service,
        board,
        edge,
        page_id,
        relationship="The inflation problem was resolved.",
        proposed_status="hypothesis",
        rationale="This wording is intentionally weak.",
        evidence_refs=[],
    )
    strong = _proposal(service, board, edge, page_id)

    rejected = service.decide_edge_revision(
        board["id"],
        edge["id"],
        weak["id"],
        outcome="rejected",
        reviewer="Jeff",
        decision_note="The wording exceeds the cited evidence.",
    )
    accepted = service.decide_edge_revision(
        board["id"],
        edge["id"],
        strong["id"],
        outcome="accepted",
        reviewer="Jeff",
        decision_note="Directly supported.",
    )
    review = service.get_edge_review(board["id"], edge["id"])
    with database.session() as session:
        findings_after = session.scalar(select(func.count()).select_from(Finding))

    assert rejected["edge"]["version"] == 1
    assert rejected["decision"]["outcome"] == "rejected"
    assert accepted["edge"]["version"] == 2
    assert accepted["edge"]["status"] == "evidenced"
    assert accepted["edge"]["style"] == "solid"
    assert accepted["decision"]["applied_version"] == 2
    assert review["current_evidence"][0]["role"] == "supporting"
    assert [item["outcome"] for item in review["history"]] == ["rejected", "accepted"]
    assert findings_after == findings_before


def test_accepting_one_competing_proposal_stales_the_other(database):
    service, _case, board, edge, page_id, _ = _review_fixture(database)
    accepted_proposal = _proposal(service, board, edge, page_id, relationship="First supported wording.")
    competing = _proposal(service, board, edge, page_id, relationship="Competing supported wording.")

    service.decide_edge_revision(
        board["id"],
        edge["id"],
        accepted_proposal["id"],
        outcome="accepted",
        reviewer="Jeff",
        decision_note="Selected.",
    )
    review = service.get_edge_review(board["id"], edge["id"])
    competing_review = next(item for item in review["proposals"] if item["id"] == competing["id"])

    assert competing_review["effective_status"] == "stale"
    with pytest.raises(
        StaleProposalError,
        match="Edge changed after this proposal; submit a replacement proposal",
    ):
        service.decide_edge_revision(
            board["id"],
            edge["id"],
            competing["id"],
            outcome="accepted",
            reviewer="Jeff",
            decision_note="Too late.",
        )
    reloaded = service.get_edge_review(board["id"], edge["id"])
    assert reloaded["edge"]["version"] == 2
    assert [item["outcome"] for item in reloaded["history"]] == ["accepted"]


def test_edit_and_accept_preserves_the_immutable_proposal(database):
    service, _case, board, edge, page_id, _ = _review_fixture(database)
    proposal = _proposal(
        service,
        board,
        edge,
        page_id,
        relationship="Original inferred wording.",
        proposed_status="inferred",
        rationale="Original rationale.",
        inference="Original explicit inference.",
    )
    evidence_ids = [reference["id"] for reference in proposal["evidence_refs"]]

    accepted = service.decide_edge_revision(
        board["id"],
        edge["id"],
        proposal["id"],
        outcome="accepted",
        reviewer="Jeff",
        decision_note="Tightened to the direct statement.",
        relationship="Edited direct wording.",
        status="evidenced",
        rationale="Edited rationale.",
        inference="",
    )
    review = service.get_edge_review(board["id"], edge["id"])
    stored_proposal = review["proposals"][0]

    assert stored_proposal["proposed_relationship"] == "Original inferred wording."
    assert stored_proposal["proposed_status"] == "inferred"
    assert stored_proposal["rationale"] == "Original rationale."
    assert stored_proposal["inference"] == "Original explicit inference."
    assert accepted["decision"]["applied_relationship"] == "Edited direct wording."
    assert accepted["decision"]["applied_status"] == "evidenced"
    assert accepted["decision"]["applied_rationale"] == "Edited rationale."
    assert accepted["decision"]["applied_inference"] == ""
    assert review["edge"]["relationship"] == "Edited direct wording."
    assert [reference["id"] for reference in review["current_evidence"]] == evidence_ids
