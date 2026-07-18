import re
from datetime import timezone

from sqlalchemy import select

from sourcery.ids import new_id
from sourcery.models import (
    Case,
    Corkboard,
    CorkboardCard,
    CorkboardEdge,
    Document,
    Entity,
    Page,
    ThreadPull,
    utcnow,
)


def _timestamp(value):
    return value.astimezone(timezone.utc).isoformat()


def _entity_dict(entity):
    return {
        "id": entity.id,
        "case_id": entity.case_id,
        "name": entity.name,
        "normalized_name": entity.normalized_name,
        "entity_type": entity.entity_type,
        "created_at": _timestamp(entity.created_at),
    }


def _board_dict(board):
    return {
        "id": board.id,
        "case_id": board.case_id,
        "name": board.name,
        "purpose": board.purpose,
        "created_at": _timestamp(board.created_at),
    }


def _card_dict(card):
    return {
        "id": card.id,
        "corkboard_id": card.corkboard_id,
        "card_type": card.card_type,
        "page_id": card.page_id,
        "entity_id": card.entity_id,
        "note": card.note,
        "x": card.x,
        "y": card.y,
        "created_at": _timestamp(card.created_at),
    }


def _edge_dict(edge):
    return {
        "id": edge.id,
        "corkboard_id": edge.corkboard_id,
        "source_card_id": edge.source_card_id,
        "target_card_id": edge.target_card_id,
        "relationship": edge.relationship,
        "status": edge.status,
        "style": edge.style,
        "version": edge.version,
        "created_at": _timestamp(edge.created_at),
        "updated_at": _timestamp(edge.updated_at),
    }


def _pull_dict(pull):
    return {
        "id": pull.id,
        "corkboard_id": pull.corkboard_id,
        "edge_id": pull.edge_id,
        "question": pull.question,
        "queries": pull.queries,
        "result_limit": pull.result_limit,
        "results": pull.results,
        "result_page_ids": pull.result_page_ids,
        "status": pull.status,
        "created_at": _timestamp(pull.created_at),
    }


class CorkboardService:
    def __init__(self, database, repository):
        self.database = database
        self.repository = repository

    def create_entity(self, *, case_id, name, entity_type):
        normalized_name = re.sub(r"\s+", " ", name.strip().lower())
        if not normalized_name:
            raise ValueError("Entity name is required")
        with self.database.session() as session:
            if session.get(Case, case_id) is None:
                raise ValueError(f"Unknown Case: {case_id}")
            existing = session.scalar(
                select(Entity).where(
                    Entity.case_id == case_id,
                    Entity.normalized_name == normalized_name,
                    Entity.entity_type == entity_type,
                )
            )
            if existing:
                return _entity_dict(existing)
            entity = Entity(
                id=new_id("entity"),
                case_id=case_id,
                name=name.strip(),
                normalized_name=normalized_name,
                entity_type=entity_type,
            )
            session.add(entity)
            session.flush()
            return _entity_dict(entity)

    def create_corkboard(self, *, case_id, name, purpose):
        with self.database.session() as session:
            if session.get(Case, case_id) is None:
                raise ValueError(f"Unknown Case: {case_id}")
            existing = session.scalar(select(Corkboard).where(Corkboard.case_id == case_id, Corkboard.name == name))
            if existing:
                return _board_dict(existing)
            board = Corkboard(id=new_id("board"), case_id=case_id, name=name, purpose=purpose)
            session.add(board)
            session.flush()
            return _board_dict(board)

    def list_corkboards(self, case_id, limit=50):
        bounded_limit = min(max(limit, 1), 50)
        with self.database.session() as session:
            if session.get(Case, case_id) is None:
                raise ValueError(f"Unknown Case: {case_id}")
            return [
                _board_dict(board)
                for board in session.scalars(
                    select(Corkboard)
                    .where(Corkboard.case_id == case_id)
                    .order_by(Corkboard.created_at, Corkboard.name)
                    .limit(bounded_limit)
                ).all()
            ]

    def pin_card(self, *, corkboard_id, page_id=None, entity_id=None, note="", x=0, y=0):
        if (page_id is None) == (entity_id is None):
            raise ValueError("A card must target exactly one Page or Entity")
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            if page_id is not None:
                page = session.get(Page, page_id)
                document = session.get(Document, page.document_id) if page else None
                if page is None or document.case_id != board.case_id:
                    raise ValueError("Page does not belong to the Corkboard Case")
                card_type = "page"
            else:
                entity = session.get(Entity, entity_id)
                if entity is None or entity.case_id != board.case_id:
                    raise ValueError("Entity does not belong to the Corkboard Case")
                card_type = "entity"
            target_clause = (
                CorkboardCard.page_id == page_id
                if page_id is not None
                else CorkboardCard.entity_id == entity_id
            )
            existing = session.scalar(
                select(CorkboardCard).where(
                    CorkboardCard.corkboard_id == corkboard_id,
                    target_clause,
                )
            )
            if existing:
                return _card_dict(existing)
            card = CorkboardCard(
                id=new_id("card"),
                corkboard_id=corkboard_id,
                card_type=card_type,
                page_id=page_id,
                entity_id=entity_id,
                note=note,
                x=x,
                y=y,
            )
            session.add(card)
            session.flush()
            return _card_dict(card)

    def update_card_position(self, corkboard_id, card_id, *, x, y):
        with self.database.session() as session:
            if session.get(Corkboard, corkboard_id) is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            card = session.get(CorkboardCard, card_id)
            if card is None or card.corkboard_id != corkboard_id:
                raise ValueError("Card does not belong to the Corkboard")
            card.x = min(max(int(x), 0), 100)
            card.y = min(max(int(y), 0), 100)
            session.flush()
            return _card_dict(card)

    def connect_cards(self, *, corkboard_id, source_card_id, target_card_id, relationship):
        relationship = relationship.strip()
        if not relationship:
            raise ValueError("Relationship is required")
        if source_card_id == target_card_id:
            raise ValueError("Red strings must connect two different cards")
        with self.database.session() as session:
            if session.get(Corkboard, corkboard_id) is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            source = session.get(CorkboardCard, source_card_id)
            target = session.get(CorkboardCard, target_card_id)
            if source is None or target is None or source.corkboard_id != corkboard_id or target.corkboard_id != corkboard_id:
                raise ValueError("Both cards must belong to the same Corkboard")
            created_at = utcnow()
            edge = CorkboardEdge(
                id=new_id("edge"),
                corkboard_id=corkboard_id,
                source_card_id=source_card_id,
                target_card_id=target_card_id,
                relationship=relationship,
                status="hypothesis",
                style="red_string",
                created_at=created_at,
                updated_at=created_at,
            )
            session.add(edge)
            session.flush()
            return _edge_dict(edge)

    def pull_thread(self, *, corkboard_id, edge_id, question, queries, limit=5):
        bounded_queries = [query.strip() for query in queries if query.strip()][:5]
        if not bounded_queries:
            raise ValueError("Pull the Thread requires at least one search query")
        bounded_limit = min(max(limit, 1), 10)
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            edge = session.get(CorkboardEdge, edge_id)
            if board is None or edge is None or edge.corkboard_id != corkboard_id:
                raise ValueError("Edge does not belong to the Corkboard")
            case_id = board.case_id

        results = []
        result_page_ids = []
        seen_pages = set()
        for query in bounded_queries:
            for result in self.repository.search(case_id=case_id, query=query, limit=bounded_limit):
                if result.get("result_type") != "source_passage" or result["page_id"] in seen_pages:
                    continue
                seen_pages.add(result["page_id"])
                result_page_ids.append(result["page_id"])
                results.append({
                    "query": query,
                    "page_id": result["page_id"],
                    "document_title": result["document_title"],
                    "page_number": result["page_number"],
                    "lightbox_url": result["lightbox_url"],
                    "match_reason": result["match_reason"],
                })

        with self.database.session() as session:
            pull = ThreadPull(
                id=new_id("pull"),
                corkboard_id=corkboard_id,
                edge_id=edge_id,
                question=question,
                queries=bounded_queries,
                result_limit=bounded_limit,
                results=results,
                result_page_ids=result_page_ids,
                status="completed",
            )
            session.add(pull)
            session.flush()
            return _pull_dict(pull)

    def get_corkboard(self, corkboard_id):
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            if board is None:
                return None
            board_payload = _board_dict(board)
            cards = [_card_dict(item) for item in session.scalars(
                select(CorkboardCard).where(CorkboardCard.corkboard_id == corkboard_id).order_by(CorkboardCard.created_at)
            ).all()]
            entities = {
                item.id: _entity_dict(item)
                for item in session.scalars(
                    select(Entity).where(Entity.id.in_([card["entity_id"] for card in cards if card["entity_id"]]))
                ).all()
            }
            edges = [_edge_dict(item) for item in session.scalars(
                select(CorkboardEdge).where(CorkboardEdge.corkboard_id == corkboard_id).order_by(CorkboardEdge.created_at)
            ).all()]
            pulls = [_pull_dict(item) for item in session.scalars(
                select(ThreadPull).where(ThreadPull.corkboard_id == corkboard_id).order_by(ThreadPull.created_at)
            ).all()]

        for card in cards:
            if card["page_id"]:
                card["page"] = self.repository.get_page(card["page_id"])
            else:
                card["entity"] = entities[card["entity_id"]]
        return {**board_payload, "cards": cards, "edges": edges, "pulls": pulls}
