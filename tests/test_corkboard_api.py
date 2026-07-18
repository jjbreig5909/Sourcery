from fastapi.testclient import TestClient

from sourcery.corkboard import CorkboardService
from sourcery.web import create_app
from test_corkboard import _case_with_pages


def _client_with_board(database, tmp_path):
    repository, case, page_id, other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(case_id=case["id"], name="Transitory framing", entity_type="concept")
    board = service.create_corkboard(case_id=case["id"], name="Interactive", purpose="Browser API test")
    client = TestClient(create_app(repository, raw_dir=tmp_path, corkboard_service=service))
    return client, service, case, board, entity, page_id, other_page_id


def test_api_lists_boards_pins_idempotently_and_moves_cards(database, tmp_path):
    client, _service, case, board, _entity, page_id, _other_page_id = _client_with_board(database, tmp_path)

    listed = client.get(f"/api/cases/{case['id']}/corkboards")
    first = client.post(
        f"/api/corkboards/{board['id']}/pins",
        json={"page_id": page_id, "x": 12, "y": 24},
    )
    repeated = client.post(
        f"/api/corkboards/{board['id']}/pins",
        json={"page_id": page_id, "x": 90, "y": 90},
    )
    moved = client.patch(
        f"/api/corkboards/{board['id']}/cards/{first.json()['card']['id']}",
        json={"x": 64, "y": 18},
    )

    assert listed.status_code == 200
    assert listed.json()["corkboards"] == [board]
    assert first.status_code == 200
    assert repeated.json()["card"]["id"] == first.json()["card"]["id"]
    assert moved.json()["card"]["x"] == 64
    assert moved.json()["card"]["y"] == 18


def test_api_connects_hypothesis_and_records_bounded_pull(database, tmp_path):
    client, service, _case, board, entity, page_id, _other_page_id = _client_with_board(database, tmp_path)
    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])

    connected = client.post(
        f"/api/corkboards/{board['id']}/edges",
        json={
            "source_card_id": page_card["id"],
            "target_card_id": entity_card["id"],
            "relationship": "This page begins the transitory account.",
        },
    )
    edge = connected.json()["edge"]
    pulled = client.post(
        f"/api/corkboards/{board['id']}/edges/{edge['id']}/pulls",
        json={
            "question": "How did the account change?",
            "queries": ["bottlenecks", "housing services", "goods markets"],
            "limit": 10,
        },
    )
    snapshot = service.get_corkboard(board["id"])

    assert connected.status_code == 200
    assert edge["status"] == "hypothesis"
    assert edge["style"] == "red_string"
    assert pulled.status_code == 200
    assert pulled.json()["pull"]["queries"] == ["bottlenecks", "housing services", "goods markets"]
    assert pulled.json()["pull"]["result_limit"] == 10
    assert snapshot["edges"][0]["status"] == "hypothesis"


def test_api_rejects_unbounded_non_json_and_cross_board_writes(database, tmp_path):
    client, service, _case, board, entity, page_id, _other_page_id = _client_with_board(database, tmp_path)
    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    other_board = service.create_corkboard(case_id=board["case_id"], name="Other", purpose="Boundary")
    other_card = service.pin_card(corkboard_id=other_board["id"], entity_id=entity["id"])

    non_json = client.post(
        f"/api/corkboards/{board['id']}/pins",
        content='{"page_id":"page_corkboard_1"}',
        headers={"content-type": "text/plain"},
    )
    too_many_queries = client.post(
        f"/api/corkboards/{board['id']}/edges/edge_unknown/pulls",
        json={"question": "Too broad", "queries": ["a", "b", "c", "d", "e", "f"], "limit": 99},
    )
    cross_board = client.post(
        f"/api/corkboards/{board['id']}/edges",
        json={
            "source_card_id": page_card["id"],
            "target_card_id": other_card["id"],
            "relationship": "Invalid cross-board edge",
        },
    )
    blank_relationship = client.post(
        f"/api/corkboards/{board['id']}/edges",
        json={
            "source_card_id": page_card["id"],
            "target_card_id": entity_card["id"],
            "relationship": "   ",
        },
    )
    unknown = client.post(
        "/api/corkboards/board_unknown/pins",
        json={"page_id": page_id},
    )

    assert non_json.status_code == 422
    assert too_many_queries.status_code == 422
    assert cross_board.status_code == 400
    assert cross_board.json() == {"detail": "Both cards must belong to the same Corkboard"}
    assert blank_relationship.status_code == 400
    assert blank_relationship.json() == {"detail": "Relationship is required"}
    assert unknown.status_code == 404
    assert unknown.json() == {"detail": "Unknown Corkboard: board_unknown"}
