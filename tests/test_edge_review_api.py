from fastapi.testclient import TestClient

from sourcery.web import create_app
from test_edge_review import _proposal, _review_fixture


def _client_with_review(database, tmp_path):
    service, case, board, edge, page_id, other_page_id = _review_fixture(database)
    client = TestClient(create_app(service.repository, raw_dir=tmp_path, corkboard_service=service))
    return client, service, case, board, edge, page_id, other_page_id


def _decision_url(board, edge, proposal):
    return f"/api/corkboards/{board['id']}/edges/{edge['id']}/proposals/{proposal['id']}/decisions"


def test_accept_edge_proposal_api(database, tmp_path):
    client, service, _case, board, edge, page_id, _ = _client_with_review(database, tmp_path)
    proposal = _proposal(service, board, edge, page_id)

    response = client.post(
        _decision_url(board, edge, proposal),
        json={"outcome": "accepted", "reviewer": "Jeff", "decision_note": "Direct support checked."},
    )

    assert response.status_code == 200
    assert response.json()["edge"]["status"] == "evidenced"
    assert response.json()["decision"]["outcome"] == "accepted"


def test_reject_and_edit_accept_edge_proposal_api(database, tmp_path):
    client, service, _case, board, edge, page_id, _ = _client_with_review(database, tmp_path)
    weak = _proposal(service, board, edge, page_id, proposed_status="hypothesis", evidence_refs=[])
    strong = _proposal(service, board, edge, page_id)

    rejected = client.post(
        _decision_url(board, edge, weak),
        json={"outcome": "rejected", "reviewer": "Jeff", "decision_note": "Overclaim."},
    )
    edited = client.post(
        _decision_url(board, edge, strong),
        json={
            "outcome": "accepted",
            "reviewer": "Jeff",
            "decision_note": "Tightened.",
            "relationship": "Edited supported wording.",
            "status": "evidenced",
            "rationale": "Exact citation checked.",
            "inference": "",
        },
    )

    assert rejected.status_code == 200
    assert rejected.json()["edge"]["version"] == 1
    assert edited.status_code == 200
    assert edited.json()["edge"]["relationship"] == "Edited supported wording."


def test_edge_decision_api_validation_boundaries(database, tmp_path):
    client, service, case, board, edge, page_id, _ = _client_with_review(database, tmp_path)
    proposal = _proposal(service, board, edge, page_id)
    url = _decision_url(board, edge, proposal)
    other_board = service.create_corkboard(case_id=case["id"], name="Other review", purpose="Boundary")

    non_json = client.post(url, content="not json", headers={"content-type": "text/plain"})
    invalid = client.post(url, json={"outcome": "maybe", "reviewer": "Jeff"})
    unknown = client.post(
        url.replace(proposal["id"], "proposal_unknown"),
        json={"outcome": "accepted", "reviewer": "Jeff"},
    )
    cross_board = client.post(
        url.replace(board["id"], other_board["id"]),
        json={"outcome": "accepted", "reviewer": "Jeff"},
    )

    assert non_json.status_code == 422
    assert invalid.status_code == 422
    assert unknown.status_code == 404
    assert cross_board.status_code == 400


def test_edge_decision_api_returns_409_for_stale_acceptance(database, tmp_path):
    client, service, _case, board, edge, page_id, _ = _client_with_review(database, tmp_path)
    winner = _proposal(service, board, edge, page_id, relationship="Winner")
    stale = _proposal(service, board, edge, page_id, relationship="Stale")
    service.decide_edge_revision(
        board["id"], edge["id"], winner["id"],
        outcome="accepted", reviewer="Jeff", decision_note="Winner.",
    )

    response = client.post(
        _decision_url(board, edge, stale),
        json={"outcome": "accepted", "reviewer": "Jeff", "decision_note": "Too late."},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Edge changed after this proposal; submit a replacement proposal"}
