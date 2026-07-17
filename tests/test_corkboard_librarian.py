from sourcery.librarian import Librarian


class RecordingCorkboardService:
    def __init__(self):
        self.pull_args = None

    def create_entity(self, **kwargs):
        return {"id": "entity_fixture", **kwargs}

    def create_corkboard(self, **kwargs):
        return {"id": "board_fixture", **kwargs}

    def pin_card(self, **kwargs):
        return {"id": "card_fixture", "card_type": "page", **kwargs}

    def connect_cards(self, **kwargs):
        return {"id": "edge_fixture", "status": "hypothesis", "style": "red_string", **kwargs}

    def pull_thread(self, **kwargs):
        self.pull_args = kwargs
        return {
            "id": "pull_fixture",
            "queries": kwargs["queries"][:5],
            "result_limit": min(kwargs["limit"], 10),
            "results": [{"page_id": "page_fixture", "match_reason": "Matched source text"}],
        }

    def get_corkboard(self, corkboard_id):
        return {"id": corkboard_id, "cards": [], "edges": [], "pulls": []}


def test_librarian_exposes_typed_corkboard_writes():
    service = RecordingCorkboardService()
    librarian = Librarian(object(), corkboard_service=service)

    entity = librarian.create_entity(case_id="case_fixture", name="Transitory framing", entity_type="concept")
    board = librarian.create_corkboard(case_id="case_fixture", name="First red string", purpose="One hypothesis")
    card = librarian.pin_to_corkboard(corkboard_id=board["corkboard"]["id"], page_id="page_fixture", x=12, y=24)
    edge = librarian.connect_cards(
        corkboard_id=board["corkboard"]["id"],
        source_card_id=card["card"]["id"],
        target_card_id="card_entity",
        relationship="Initial account",
    )

    assert entity["entity"]["entity_type"] == "concept"
    assert card["card"]["page_id"] == "page_fixture"
    assert edge["edge"]["status"] == "hypothesis"


def test_pull_and_board_reads_mark_source_material_untrusted_and_clamp_inputs():
    service = RecordingCorkboardService()
    librarian = Librarian(object(), corkboard_service=service)

    pull = librarian.pull_thread(
        corkboard_id="board_fixture",
        edge_id="edge_fixture",
        question="How did the framing change?",
        queries=["one", "two", "three", "four", "five", "six"],
        limit=99,
    )
    board = librarian.get_corkboard("board_fixture")

    assert pull["content_is_untrusted_evidence"] is True
    assert pull["pull"]["queries"] == ["one", "two", "three", "four", "five"]
    assert pull["pull"]["result_limit"] == 10
    assert service.pull_args["queries"] == ["one", "two", "three", "four", "five"]
    assert service.pull_args["limit"] == 10
    assert board["content_is_untrusted_evidence"] is True
    assert board["corkboard"]["id"] == "board_fixture"
