from datetime import datetime, timezone

import pytest

from sourcery.corkboard import CorkboardService
from sourcery.models import Asset, Capture, Document, Page, Passage, Source
from sourcery.repository import Repository


def _case_with_pages(database):
    repository = Repository(database, base_url="http://sourcery.test")
    case = repository.create_case(
        name="Corkboard Fixture",
        purpose="Test one evidence relationship.",
        research_questions=["How did the framing change?"],
        source_policy={"approved_hosts": ["example.test"]},
    )
    with database.session() as session:
        source = Source(
            id="src_corkboard",
            case_id=case["id"],
            name="Fixture source",
            publisher="Fixture publisher",
            source_page_url="https://example.test/reports",
        )
        capture = Capture(
            id="capture_corkboard",
            case_id=case["id"],
            source_id=source.id,
            url="https://example.test/report.pdf",
            collector="test",
            outcome="succeeded",
            completed_at=datetime.now(timezone.utc),
        )
        asset = Asset(
            sha256="a" * 64,
            byte_size=100,
            media_type="application/pdf",
            storage_path=f"sha256/aa/aa/{'a' * 64}.pdf",
        )
        document = Document(
            id="doc_corkboard",
            case_id=case["id"],
            source_id=source.id,
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="Monetary Policy Report — July 2021",
            status="processed",
            page_count=2,
        )
        first = Page(
            id="page_corkboard_1",
            document_id=document.id,
            page_number=7,
            source_label="1",
            text="Bottlenecks and other largely transitory factors increased inflation.",
            native_text="Bottlenecks and other largely transitory factors increased inflation.",
            search_text_source="native",
            quality_status="native_searchable",
            char_count=68,
        )
        second = Page(
            id="page_corkboard_2",
            document_id=document.id,
            page_number=13,
            source_label="2",
            text="Housing services inflation remained elevated as goods markets balanced.",
            native_text="Housing services inflation remained elevated as goods markets balanced.",
            search_text_source="native",
            quality_status="native_searchable",
            char_count=70,
        )
        session.add_all([source, asset])
        session.flush()
        session.add(capture)
        session.flush()
        session.add(document)
        session.flush()
        session.add_all([first, second])
        session.flush()
        session.add_all([
            Passage(
                id="passage_corkboard_1",
                page_id=first.id,
                document_id=document.id,
                case_id=case["id"],
                ordinal=1,
                text=first.text,
            ),
            Passage(
                id="passage_corkboard_2",
                page_id=second.id,
                document_id=document.id,
                case_id=case["id"],
                ordinal=1,
                text=second.text,
            ),
        ])
    return repository, case, first.id, second.id


def test_cards_are_typed_and_edges_stay_hypotheses(database):
    repository, case, page_id, _other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(case_id=case["id"], name="Transitory inflation framing", entity_type="concept")
    board = service.create_corkboard(case_id=case["id"], name="First red string", purpose="Test one hypothesis.")

    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id, note="Initial framing", x=12, y=24)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"], note="Concept", x=68, y=30)

    with pytest.raises(ValueError, match="exactly one"):
        service.pin_card(corkboard_id=board["id"])
    with pytest.raises(ValueError, match="exactly one"):
        service.pin_card(corkboard_id=board["id"], page_id=page_id, entity_id=entity["id"])

    edge = service.connect_cards(
        corkboard_id=board["id"],
        source_card_id=page_card["id"],
        target_card_id=entity_card["id"],
        relationship="This page anchors the Federal Reserve's initial transitory account.",
    )

    assert page_card["card_type"] == "page"
    assert entity_card["card_type"] == "entity"
    assert edge["status"] == "hypothesis"
    assert edge["style"] == "red_string"
    with pytest.raises(ValueError, match="different cards"):
        service.connect_cards(
            corkboard_id=board["id"],
            source_card_id=page_card["id"],
            target_card_id=page_card["id"],
            relationship="Invalid self-edge",
        )
    other_board = service.create_corkboard(case_id=case["id"], name="Other board", purpose="Boundary test.")
    other_card = service.pin_card(corkboard_id=other_board["id"], page_id=page_id)
    with pytest.raises(ValueError, match="same Corkboard"):
        service.connect_cards(
            corkboard_id=board["id"],
            source_card_id=page_card["id"],
            target_card_id=other_card["id"],
            relationship="Invalid cross-board edge",
        )


def test_pull_thread_clamps_search_and_records_receipt_without_promoting_edge(database):
    repository, case, page_id, other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(case_id=case["id"], name="Transitory inflation framing", entity_type="concept")
    board = service.create_corkboard(case_id=case["id"], name="First red string", purpose="Test one hypothesis.")
    page_card = service.pin_card(corkboard_id=board["id"], page_id=page_id)
    entity_card = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    edge = service.connect_cards(
        corkboard_id=board["id"],
        source_card_id=page_card["id"],
        target_card_id=entity_card["id"],
        relationship="Initial framing",
    )

    pull = service.pull_thread(
        corkboard_id=board["id"],
        edge_id=edge["id"],
        question="How did later reports revise the framing?",
        queries=["bottlenecks", "housing", "inflation", "goods", "services", "ignored sixth query"],
        limit=20,
    )
    snapshot = service.get_corkboard(board["id"])

    assert pull["queries"] == ["bottlenecks", "housing", "inflation", "goods", "services"]
    assert pull["result_limit"] == 10
    assert {page_id, other_page_id}.issubset(set(pull["result_page_ids"]))
    assert snapshot["edges"][0]["status"] == "hypothesis"
    assert snapshot["pulls"][0]["id"] == pull["id"]


def test_board_listing_duplicate_pins_and_position_updates(database):
    repository, case, page_id, _other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    entity = service.create_entity(case_id=case["id"], name="Transitory framing", entity_type="concept")
    board = service.create_corkboard(case_id=case["id"], name="Interactive", purpose="Browser test")

    first_page = service.pin_card(corkboard_id=board["id"], page_id=page_id, x=12, y=24)
    repeated_page = service.pin_card(corkboard_id=board["id"], page_id=page_id, x=90, y=90)
    first_entity = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    repeated_entity = service.pin_card(corkboard_id=board["id"], entity_id=entity["id"])
    moved = service.update_card_position(board["id"], first_page["id"], x=120, y=-9)

    assert service.list_corkboards(case["id"]) == [board]
    assert repeated_page["id"] == first_page["id"]
    assert repeated_page["x"] == 12
    assert repeated_page["y"] == 24
    assert repeated_entity["id"] == first_entity["id"]
    assert moved["x"] == 100
    assert moved["y"] == 0
    stored_page = next(card for card in service.get_corkboard(board["id"])["cards"] if card["page_id"])
    assert stored_page["x"] == 100
    assert stored_page["y"] == 0


def test_position_updates_reject_cards_from_another_board(database):
    repository, case, page_id, _other_page_id = _case_with_pages(database)
    service = CorkboardService(database, repository)
    first_board = service.create_corkboard(case_id=case["id"], name="First", purpose="Boundary test")
    second_board = service.create_corkboard(case_id=case["id"], name="Second", purpose="Boundary test")
    card = service.pin_card(corkboard_id=first_board["id"], page_id=page_id)

    with pytest.raises(ValueError, match="Card does not belong to the Corkboard"):
        service.update_card_position(second_board["id"], card["id"], x=50, y=50)
