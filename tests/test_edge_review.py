import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from sourcery.corkboard import CorkboardService
from sourcery.edge_review import normalize_excerpt, style_for_status
from sourcery.models import CorkboardEdge
from test_corkboard import _case_with_pages


def _edge_fixture(database):
    repository, case, page_id, _ = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(
        case_id=case["id"],
        name="Framing",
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
    return service, edge


def test_edge_state_helpers_and_existing_edge_version(database):
    _service, edge = _edge_fixture(database)

    assert edge["version"] == 1
    assert edge["updated_at"] == edge["created_at"]
    assert style_for_status("evidenced") == "solid"
    assert normalize_excerpt("  supply\n chain   bottlenecks ") == "supply chain bottlenecks"


def test_database_rejects_an_invalid_edge_state_style_pair(database):
    _service, edge = _edge_fixture(database)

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
