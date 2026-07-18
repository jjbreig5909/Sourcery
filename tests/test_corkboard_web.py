from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sourcery.web import create_app


class CorkboardServiceFixture:
    def get_corkboard(self, corkboard_id):
        if corkboard_id != "board_fixture":
            return None
        return {
            "id": corkboard_id,
            "name": "First red string",
            "purpose": "Trace one changing policy account.",
            "cards": [
                {
                    "id": "card_page",
                    "card_type": "page",
                    "x": 12,
                    "y": 24,
                    "note": "Initial framing",
                    "page": {
                        "document_title": "Monetary Policy Report — July 2021",
                        "page_number": 7,
                        "text": "Bottlenecks and other largely transitory factors increased inflation.",
                        "lightbox_url": "http://testserver/lightbox/pages/page_fixture",
                    },
                },
                {
                    "id": "card_entity",
                    "card_type": "entity",
                    "x": 68,
                    "y": 30,
                    "note": "Concept",
                    "entity": {"name": "Transitory inflation framing", "entity_type": "concept"},
                },
            ],
            "edges": [
                {
                    "id": "edge_fixture",
                    "source_card_id": "card_page",
                    "target_card_id": "card_entity",
                    "relationship": "This page anchors the Federal Reserve's initial transitory account.",
                    "status": "hypothesis",
                    "style": "red_string",
                    "version": 1,
                    "review": {
                        "edge": {"id": "edge_fixture", "version": 1},
                        "current_evidence": [],
                        "proposals": [
                            {
                                "id": "proposal_fixture",
                                "base_version": 1,
                                "base_relationship": "Initial account.",
                                "base_status": "hypothesis",
                                "proposed_relationship": "The report attributed inflation partly to transitory bottlenecks.",
                                "proposed_status": "evidenced",
                                "proposed_style": "solid",
                                "rationale": "The cited Page states the attribution directly.",
                                "inference": "",
                                "authoring_agent": "Codex",
                                "effective_status": "pending",
                                "evidence_refs": [
                                    {
                                        "role": "supporting",
                                        "excerpt": "Bottlenecks and other largely transitory factors increased inflation.",
                                        "note": "Direct statement.",
                                        "document_title": "Monetary Policy Report — July 2021",
                                        "page_number": 7,
                                        "lightbox_url": "http://testserver/lightbox/pages/page_fixture",
                                    },
                                    {
                                        "role": "limiting",
                                        "excerpt": "Goods markets later balanced.",
                                        "note": "Limits the time scope.",
                                        "document_title": "Monetary Policy Report — March 2024",
                                        "page_number": 12,
                                        "lightbox_url": "http://testserver/lightbox/pages/page_later",
                                    },
                                ],
                                "decision": None,
                            }
                        ],
                        "history": [
                            {
                                "id": "decision_rejected",
                                "proposal_id": "proposal_weak",
                                "outcome": "rejected",
                                "reviewer": "Jeff",
                                "decision_note": "The wording exceeds the cited evidence.",
                                "observed_version": 1,
                            }
                        ],
                    },
                }
            ],
            "pulls": [
                {
                    "id": "pull_fixture",
                    "edge_id": "edge_fixture",
                    "question": "How did later reports revise the framing?",
                    "queries": ["transitory OR bottlenecks"],
                    "results": [
                        {
                            "query": "transitory OR bottlenecks",
                            "page_id": "page_fixture",
                            "document_title": "Monetary Policy Report — July 2021",
                            "page_number": 7,
                            "lightbox_url": "http://testserver/lightbox/pages/page_fixture",
                            "match_reason": "PostgreSQL English full-text search",
                        }
                    ],
                    "result_page_ids": ["page_fixture"],
                    "status": "completed",
                }
            ],
        }


class EmptyRepository:
    pass


def test_corkboard_renders_page_entity_hypothesis_and_pull_receipt(tmp_path):
    client = TestClient(
        create_app(EmptyRepository(), raw_dir=tmp_path, corkboard_service=CorkboardServiceFixture())
    )

    response = client.get("/corkboard/board_fixture")

    assert response.status_code == 200
    assert "First red string" in response.text
    assert "Monetary Policy Report — July 2021" in response.text
    assert 'href="http://testserver/lightbox/pages/page_fixture"' in response.text
    assert "Transitory inflation framing" in response.text
    assert "Hypothesis" in response.text
    assert "red string" in response.text
    assert "This page anchors the Federal Reserve&#39;s initial transitory account." in response.text
    assert "Pull the Thread receipt" in response.text
    assert "transitory OR bottlenecks" in response.text
    assert 'type="module" src="http://testserver/static/corkboard.js"' in response.text
    assert 'data-corkboard-id="board_fixture"' in response.text
    assert 'tabindex="0"' in response.text
    assert 'data-card-id="card_page"' in response.text
    assert 'data-edge-id="edge_fixture"' in response.text
    assert "<svg" in response.text
    assert "Connect cards" in response.text
    assert "Pull the Thread" in response.text
    assert 'href="http://testserver/lightbox/pages/page_fixture"' in response.text
    assert 'role="status"' in response.text
    assert "1 pending proposal" in response.text
    assert "Proposed: Evidenced" in response.text
    assert "Base version 1" in response.text
    assert "Supporting evidence" in response.text
    assert "Limiting evidence" in response.text
    assert "Accept proposal" in response.text
    assert "Edit and accept" in response.text
    assert "Reject proposal" in response.text
    assert 'data-proposal-id="proposal_fixture"' in response.text
    assert "The wording exceeds the cited evidence." in response.text


@pytest.mark.parametrize(
    ("status", "style", "label"),
    [
        ("hypothesis", "red_string", "Hypothesis · red string"),
        ("inferred", "dashed", "Inferred · dashed"),
        ("evidenced", "solid", "Evidenced · solid"),
        ("snipped", "snipped", "Snipped · retained"),
    ],
)
def test_corkboard_renders_distinct_edge_states(tmp_path, status, style, label):
    service = CorkboardServiceFixture()
    board = service.get_corkboard("board_fixture")
    board = deepcopy(board)
    board["edges"][0]["status"] = status
    board["edges"][0]["style"] = style
    board["edges"][0]["review"]["edge"].update({"status": status, "style": style})
    service.get_corkboard = lambda _corkboard_id: board
    client = TestClient(create_app(EmptyRepository(), raw_dir=tmp_path, corkboard_service=service))

    response = client.get("/corkboard/board_fixture")

    assert response.status_code == 200
    assert f"edge--{style}" in response.text
    assert label in response.text


def test_unknown_corkboard_is_not_found(tmp_path):
    client = TestClient(
        create_app(EmptyRepository(), raw_dir=tmp_path, corkboard_service=CorkboardServiceFixture())
    )

    assert client.get("/corkboard/board_unknown").status_code == 404


def test_current_proof_excerpt_has_dark_surface_contrast():
    css = (Path(__file__).parents[1] / "src/sourcery/static/corkboard.css").read_text()

    assert ".current-proof blockquote { color: #d7e3e8; }" in css
