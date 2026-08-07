from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from sourcery.corkboard import CorkboardService
from sourcery.models import CorkboardEdge, Finding, ThreadWatchRun
from test_corkboard import _case_with_pages


def _watch_fixture(database):
    repository, case, page_id, other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(case_id=case["id"], name="Transitory framing", entity_type="concept")
    board = service.create_corkboard(case_id=case["id"], name="Watch board", purpose="Watch new evidence")
    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    edge = service.connect_cards(
        corkboard_id=board["id"],
        source_card_id=page_card["id"],
        target_card_id=entity_card["id"],
        relationship="Initial transitory framing",
    )
    return repository, service, case, board, edge, page_id, other_page_id


def test_thread_watch_records_only_trigger_document_results_idempotently_without_mutating_edge(database):
    _repository, service, case, board, edge, page_id, other_page_id = _watch_fixture(database)

    watch = service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Watch later reports for direct changes to the inflation framing.",
        queries=["bottlenecks", "housing inflation"],
        result_limit=5,
    )
    first = service.run_thread_watches_for_document(case_id=case["id"], document_id="doc_corkboard")
    second = service.run_thread_watches_for_document(case_id=case["id"], document_id="doc_corkboard")
    snapshot = service.get_corkboard(board["id"])

    assert watch["enabled"] is True
    assert first["watch_runs"][0]["created"] is True
    assert first["watch_runs"][0]["outcome"] == "candidate_evidence"
    assert set(first["watch_runs"][0]["result_page_ids"]) == {page_id, other_page_id}
    assert {item["passage_id"] for item in first["watch_runs"][0]["results"]} == {
        "passage_corkboard_1", "passage_corkboard_2"
    }
    assert all(item["source_label"] in {"1", "2"} and item["excerpt"] for item in first["watch_runs"][0]["results"])
    assert second["watch_runs"][0]["created"] is False
    assert second["watch_runs"][0]["id"] == first["watch_runs"][0]["id"]
    assert snapshot["edges"][0]["status"] == "hypothesis"
    assert snapshot["edges"][0]["version"] == 1
    assert snapshot["edges"][0]["thread_watch"]["id"] == watch["id"]
    with database.session() as session:
        assert session.scalars(select(CorkboardEdge)).one().status == "hypothesis"
        assert session.scalars(select(ThreadWatchRun)).one().document_id == "doc_corkboard"


def test_thread_watch_result_limit_caps_the_complete_multi_query_receipt(database):
    _repository, service, case, board, edge, _page_id, _other_page_id = _watch_fixture(database)
    service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Keep the complete receipt bounded across every query.",
        queries=["bottlenecks", "housing inflation"],
        result_limit=1,
    )

    result = service.run_thread_watches_for_document(case_id=case["id"], document_id="doc_corkboard")

    assert len(result["watch_runs"][0]["results"]) == 1
    assert len(result["watch_runs"][0]["result_page_ids"]) == 1


def test_thread_watch_enforces_one_stable_configuration_and_boundary(database):
    _repository, service, _case, board, edge, _page_id, _other_page_id = _watch_fixture(database)

    first = service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Watch the specific question.",
        queries=["bottlenecks"],
        result_limit=1,
    )
    repeated = service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Watch the specific question.",
        queries=["bottlenecks"],
        result_limit=1,
    )

    assert repeated["id"] == first["id"]
    with pytest.raises(ValueError, match="configuration differs"):
        service.watch_edge(
            corkboard_id=board["id"],
            edge_id=edge["id"],
            description="Changed scope.",
            queries=["bottlenecks"],
            result_limit=1,
        )
    with pytest.raises(ValueError, match="between 1 and 5"):
        service.watch_edge(
            corkboard_id=board["id"],
            edge_id=edge["id"],
            description="Invalid.",
            queries=[],
            result_limit=1,
        )

    disabled = service.set_thread_watch_enabled(corkboard_id=board["id"], edge_id=edge["id"], enabled=False)
    assert disabled["enabled"] is False
    assert service.has_enabled_thread_watches(_case["id"]) is False
    enabled = service.set_thread_watch_enabled(corkboard_id=board["id"], edge_id=edge["id"], enabled=True)
    assert enabled["enabled"] is True


def test_thread_watch_records_a_bounded_failure_receipt(database):
    repository, service, case, board, edge, _page_id, _other_page_id = _watch_fixture(database)
    service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Record a durable receipt if bounded retrieval fails.",
        queries=["bottlenecks"],
        result_limit=5,
    )
    repository.search_document = lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("temporary query failure"))

    result = service.run_thread_watches_for_document(case_id=case["id"], document_id="doc_corkboard")

    run = result["watch_runs"][0]
    assert run["outcome"] == "failed"
    assert run["failure"] == {"error_type": "RuntimeError", "message": "temporary query failure"}
    assert run["results"] == []


def test_finding_recheck_is_read_only_and_limited_to_later_candidate_runs(database):
    repository, service, case, board, edge, _page_id, _other_page_id = _watch_fixture(database)
    created_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    repository.cache_finding({
        "id": "finding_watch_fixture",
        "case_id": case["id"],
        "title": "Existing assessment",
        "question": "What changed?",
        "status": "verified",
        "current_assessment": "Initial assessment.",
        "content": "# Existing assessment\n",
        "path": "cases/corkboard-fixture/findings/finding_watch_fixture.md",
        "citations": [],
        "counterevidence": [],
        "coverage_limitations": "Fixture scope.",
        "authoring_agent": "test",
        "authoring_model": None,
        "created_at": created_at,
        "updated_at": created_at,
    })
    service.watch_edge(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        description="Watch changed framing.",
        queries=["bottlenecks"],
        result_limit=5,
    )
    service.run_thread_watches_for_document(case_id=case["id"], document_id="doc_corkboard")

    rechecks = service.list_findings_needing_recheck(case["id"])

    assert rechecks["findings"][0]["id"] == "finding_watch_fixture"
    assert rechecks["candidate_runs"]
    assert "does not assert" in rechecks["recheck_scope"]
    with database.session() as session:
        assert session.get(Finding, "finding_watch_fixture").current_assessment == "Initial assessment."
