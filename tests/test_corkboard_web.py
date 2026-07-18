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


def test_unknown_corkboard_is_not_found(tmp_path):
    client = TestClient(
        create_app(EmptyRepository(), raw_dir=tmp_path, corkboard_service=CorkboardServiceFixture())
    )

    assert client.get("/corkboard/board_unknown").status_code == 404
