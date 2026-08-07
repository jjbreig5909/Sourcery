import re
from datetime import timezone

from sqlalchemy import select

from sourcery.edge_review import (
    EVIDENCE_ROLES,
    StaleProposalError,
    normalize_excerpt,
    optional_text,
    required_text,
    style_for_status,
)
from sourcery.ids import new_id
from sourcery.models import (
    Case,
    Corkboard,
    CorkboardCard,
    CorkboardEdge,
    Document,
    EdgeEvidenceRef,
    EdgeRevisionDecision,
    EdgeRevisionProposal,
    Entity,
    Page,
    ThreadPull,
    utcnow,
)
from sourcery.thread_watch import ThreadWatchService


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


def _evidence_ref_dict(reference, page):
    return {
        "id": reference.id,
        "proposal_id": reference.proposal_id,
        "page_id": reference.page_id,
        "role": reference.role,
        "excerpt": reference.excerpt,
        "note": reference.note,
        "document_title": page["document_title"],
        "page_number": page["page_number"],
        "lightbox_url": page["lightbox_url"],
        "created_at": _timestamp(reference.created_at),
    }


def _decision_dict(decision):
    return {
        "id": decision.id,
        "proposal_id": decision.proposal_id,
        "outcome": decision.outcome,
        "reviewer": decision.reviewer,
        "decision_note": decision.decision_note,
        "observed_version": decision.observed_version,
        "observed_relationship": decision.observed_relationship,
        "observed_status": decision.observed_status,
        "observed_style": decision.observed_style,
        "applied_relationship": decision.applied_relationship,
        "applied_status": decision.applied_status,
        "applied_style": decision.applied_style,
        "applied_rationale": decision.applied_rationale,
        "applied_inference": decision.applied_inference,
        "applied_version": decision.applied_version,
        "created_at": _timestamp(decision.created_at),
    }


def _proposal_dict(proposal, evidence_refs, edge_version, decision=None):
    effective_status = decision.outcome if decision else (
        "pending" if proposal.base_version == edge_version else "stale"
    )
    return {
        "id": proposal.id,
        "edge_id": proposal.edge_id,
        "base_version": proposal.base_version,
        "base_relationship": proposal.base_relationship,
        "base_status": proposal.base_status,
        "base_style": proposal.base_style,
        "proposed_relationship": proposal.proposed_relationship,
        "proposed_status": proposal.proposed_status,
        "proposed_style": proposal.proposed_style,
        "rationale": proposal.rationale,
        "inference": proposal.inference,
        "authoring_agent": proposal.authoring_agent,
        "authoring_model": proposal.authoring_model,
        "effective_status": effective_status,
        "evidence_refs": evidence_refs,
        "decision": _decision_dict(decision) if decision else None,
        "created_at": _timestamp(proposal.created_at),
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
        self.thread_watches = ThreadWatchService(database, repository)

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

    def propose_edge_revision(
        self,
        *,
        corkboard_id,
        edge_id,
        relationship,
        proposed_status,
        rationale,
        evidence_refs,
        authoring_agent,
        inference="",
        authoring_model=None,
    ):
        relationship = required_text(relationship, "Relationship", 2000)
        rationale = required_text(rationale, "Rationale")
        inference = optional_text(inference, "Inference")
        authoring_agent = required_text(authoring_agent, "Authoring agent", 200)
        authoring_model = optional_text(authoring_model, "Authoring model", 200) or None
        proposed_style = style_for_status(proposed_status)
        if len(evidence_refs) > 50:
            raise ValueError("A proposal may cite at most 50 Pages")

        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            edge = session.get(CorkboardEdge, edge_id)
            if edge is None:
                raise ValueError(f"Unknown edge: {edge_id}")
            if edge.corkboard_id != corkboard_id:
                raise ValueError("Edge does not belong to the Corkboard")

            prepared_refs = []
            unique_refs = set()
            roles = set()
            for raw_reference in evidence_refs:
                try:
                    page_id = raw_reference["page_id"]
                    role = raw_reference["role"]
                    raw_excerpt = raw_reference["excerpt"]
                    raw_note = raw_reference["note"]
                except (KeyError, TypeError) as error:
                    raise ValueError("Evidence references require page_id, role, excerpt, and note") from error
                if role not in EVIDENCE_ROLES:
                    raise ValueError(f"Unsupported evidence role: {role}")
                excerpt = required_text(normalize_excerpt(raw_excerpt), "Evidence excerpt")
                note = required_text(raw_note, "Evidence note", 2000)
                row = session.execute(
                    select(Page, Document)
                    .join(Document, Document.id == Page.document_id)
                    .where(Page.id == page_id)
                ).one_or_none()
                if row is None or row[1].case_id != board.case_id:
                    raise ValueError("Page does not belong to the Corkboard Case")
                page, _document = row
                if excerpt not in normalize_excerpt(page.text):
                    raise ValueError("Evidence excerpt does not occur on the cited Page")
                unique_key = (page_id, role, excerpt)
                if unique_key in unique_refs:
                    raise ValueError("Duplicate evidence reference")
                unique_refs.add(unique_key)
                roles.add(role)
                prepared_refs.append((page_id, role, excerpt, note))

            if proposed_status == "inferred":
                if "supporting" not in roles:
                    raise ValueError("Inferred edges require supporting evidence")
                if not inference:
                    raise ValueError("Inferred edges require explicit inference")
            elif proposed_status == "evidenced" and "supporting" not in roles:
                raise ValueError("Evidenced edges require supporting evidence")
            elif proposed_status == "snipped" and not prepared_refs:
                raise ValueError("Snipped edges require cited evidence")

            proposal = EdgeRevisionProposal(
                id=new_id("proposal"),
                edge_id=edge.id,
                base_version=edge.version,
                base_relationship=edge.relationship,
                base_status=edge.status,
                base_style=edge.style,
                proposed_relationship=relationship,
                proposed_status=proposed_status,
                proposed_style=proposed_style,
                rationale=rationale,
                inference=inference,
                authoring_agent=authoring_agent,
                authoring_model=authoring_model,
            )
            session.add(proposal)
            session.flush()
            references = []
            for page_id, role, excerpt, note in prepared_refs:
                reference = EdgeEvidenceRef(
                    id=new_id("evidence"),
                    proposal_id=proposal.id,
                    page_id=page_id,
                    role=role,
                    excerpt=excerpt,
                    note=note,
                )
                session.add(reference)
                session.flush()
                references.append(_evidence_ref_dict(reference, self.repository.get_page(page_id)))
            return _proposal_dict(proposal, references, edge.version)

    def decide_edge_revision(
        self,
        corkboard_id,
        edge_id,
        proposal_id,
        *,
        outcome,
        reviewer,
        decision_note="",
        relationship=None,
        status=None,
        rationale=None,
        inference=None,
    ):
        if outcome not in {"accepted", "rejected"}:
            raise ValueError(f"Unsupported decision outcome: {outcome}")
        reviewer_value = required_text(reviewer, "Reviewer", 200)
        decision_note_value = optional_text(decision_note, "Decision note", 2000)
        if outcome == "rejected" and not decision_note_value:
            raise ValueError("Rejected proposals require a decision note")

        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            proposal = session.get(EdgeRevisionProposal, proposal_id)
            if proposal is None:
                raise ValueError(f"Unknown proposal: {proposal_id}")
            if proposal.edge_id != edge_id:
                raise ValueError("Proposal does not belong to the edge")
            existing_decision = session.scalar(
                select(EdgeRevisionDecision).where(EdgeRevisionDecision.proposal_id == proposal_id)
            )
            if existing_decision is not None:
                raise ValueError("Proposal already has a decision")

            if outcome == "accepted":
                edge = session.scalar(
                    select(CorkboardEdge)
                    .where(
                        CorkboardEdge.id == edge_id,
                        CorkboardEdge.corkboard_id == corkboard_id,
                    )
                    .with_for_update()
                )
            else:
                edge = session.get(CorkboardEdge, edge_id)
                if edge is not None and edge.corkboard_id != corkboard_id:
                    edge = None
            if edge is None:
                raise ValueError("Edge does not belong to the Corkboard")

            observed_version = edge.version
            observed_relationship = edge.relationship
            observed_status = edge.status
            observed_style = edge.style

            if outcome == "rejected":
                decision = EdgeRevisionDecision(
                    id=new_id("decision"),
                    proposal_id=proposal.id,
                    outcome="rejected",
                    reviewer=reviewer_value,
                    decision_note=decision_note_value,
                    observed_version=observed_version,
                    observed_relationship=observed_relationship,
                    observed_status=observed_status,
                    observed_style=observed_style,
                )
                session.add(decision)
                session.flush()
                return {"edge": _edge_dict(edge), "decision": _decision_dict(decision)}

            if edge.version != proposal.base_version:
                raise StaleProposalError(
                    "Edge changed after this proposal; submit a replacement proposal"
                )
            relationship_value = (
                proposal.proposed_relationship
                if relationship is None
                else required_text(relationship, "Relationship", 2000)
            )
            status_value = proposal.proposed_status if status is None else status
            style_value = style_for_status(status_value)
            rationale_value = (
                proposal.rationale
                if rationale is None
                else required_text(rationale, "Rationale")
            )
            inference_value = (
                proposal.inference
                if inference is None
                else optional_text(inference, "Inference")
            )
            references = session.scalars(
                select(EdgeEvidenceRef).where(EdgeEvidenceRef.proposal_id == proposal.id)
            ).all()
            roles = {reference.role for reference in references}
            if status_value == "inferred":
                if "supporting" not in roles:
                    raise ValueError("Inferred edges require supporting evidence")
                if not inference_value:
                    raise ValueError("Inferred edges require explicit inference")
            elif status_value == "evidenced" and "supporting" not in roles:
                raise ValueError("Evidenced edges require supporting evidence")
            elif status_value == "snipped" and not references:
                raise ValueError("Snipped edges require cited evidence")

            next_version = edge.version + 1
            decision = EdgeRevisionDecision(
                id=new_id("decision"),
                proposal_id=proposal.id,
                outcome="accepted",
                reviewer=reviewer_value,
                decision_note=decision_note_value,
                observed_version=observed_version,
                observed_relationship=observed_relationship,
                observed_status=observed_status,
                observed_style=observed_style,
                applied_relationship=relationship_value,
                applied_status=status_value,
                applied_style=style_value,
                applied_rationale=rationale_value,
                applied_inference=inference_value,
                applied_version=next_version,
            )
            session.add(decision)
            edge.relationship = relationship_value
            edge.status = status_value
            edge.style = style_value
            edge.version = next_version
            edge.updated_at = utcnow()
            session.flush()
            return {"edge": _edge_dict(edge), "decision": _decision_dict(decision)}

    def get_edge_review(self, corkboard_id, edge_id):
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            edge = session.get(CorkboardEdge, edge_id)
            if edge is None:
                raise ValueError(f"Unknown edge: {edge_id}")
            if edge.corkboard_id != corkboard_id:
                raise ValueError("Edge does not belong to the Corkboard")
            proposals = session.scalars(
                select(EdgeRevisionProposal)
                .where(EdgeRevisionProposal.edge_id == edge_id)
                .order_by(EdgeRevisionProposal.created_at, EdgeRevisionProposal.id)
            ).all()
            proposal_ids = [proposal.id for proposal in proposals]
            references = (
                session.scalars(
                    select(EdgeEvidenceRef)
                    .where(EdgeEvidenceRef.proposal_id.in_(proposal_ids))
                    .order_by(EdgeEvidenceRef.created_at, EdgeEvidenceRef.id)
                ).all()
                if proposal_ids
                else []
            )
            references_by_proposal = {proposal_id: [] for proposal_id in proposal_ids}
            for reference in references:
                references_by_proposal[reference.proposal_id].append(
                    _evidence_ref_dict(reference, self.repository.get_page(reference.page_id))
                )
            decisions = (
                session.scalars(
                    select(EdgeRevisionDecision)
                    .where(EdgeRevisionDecision.proposal_id.in_(proposal_ids))
                    .order_by(EdgeRevisionDecision.created_at, EdgeRevisionDecision.id)
                ).all()
                if proposal_ids
                else []
            )
            decisions_by_proposal = {decision.proposal_id: decision for decision in decisions}
            current_decision = next(
                (
                    decision
                    for decision in decisions
                    if decision.outcome == "accepted" and decision.applied_version == edge.version
                ),
                None,
            )
            return {
                "edge": _edge_dict(edge),
                "current_evidence": (
                    references_by_proposal[current_decision.proposal_id]
                    if current_decision
                    else []
                ),
                "proposals": [
                    _proposal_dict(
                        proposal,
                        references_by_proposal[proposal.id],
                        edge.version,
                        decisions_by_proposal.get(proposal.id),
                    )
                    for proposal in proposals
                ],
                "history": [_decision_dict(decision) for decision in decisions],
            }

    def lookup_entities(self, case_id, query, entity_type=None, limit=20):
        normalized_query = query.strip().casefold()
        bounded_limit = min(max(int(limit), 1), 20)
        with self.database.session() as session:
            if session.get(Case, case_id) is None:
                raise ValueError(f"Unknown Case: {case_id}")
            statement = select(Entity).where(Entity.case_id == case_id)
            if normalized_query:
                statement = statement.where(Entity.normalized_name.contains(normalized_query, autoescape=True))
            if entity_type:
                statement = statement.where(Entity.entity_type == entity_type)
            entities = session.scalars(
                statement.order_by(Entity.normalized_name, Entity.entity_type, Entity.id).limit(bounded_limit)
            ).all()
            return {
                "lookup_scope": "curated_case_entities",
                "limit": bounded_limit,
                "entities": [_entity_dict(entity) for entity in entities],
            }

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

    def watch_edge(self, *, corkboard_id, edge_id, description, queries, result_limit=5):
        return self.thread_watches.watch_edge(
            corkboard_id=corkboard_id,
            edge_id=edge_id,
            description=description,
            queries=queries,
            result_limit=result_limit,
        )

    def get_thread_watch(self, corkboard_id, edge_id):
        return self.thread_watches.get_thread_watch(corkboard_id, edge_id)

    def set_thread_watch_enabled(self, *, corkboard_id, edge_id, enabled):
        return self.thread_watches.set_enabled(corkboard_id=corkboard_id, edge_id=edge_id, enabled=enabled)

    def run_thread_watches_for_document(self, *, case_id, document_id):
        return self.thread_watches.run_watches_for_document(case_id=case_id, document_id=document_id)

    def has_enabled_thread_watches(self, case_id):
        return self.thread_watches.has_enabled_watches(case_id)

    def list_findings_needing_recheck(self, case_id, limit=20):
        return self.thread_watches.list_findings_needing_recheck(case_id, limit=limit)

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
        for edge in edges:
            edge["review"] = self.get_edge_review(corkboard_id, edge["id"])
            edge["thread_watch"] = self.thread_watches.get_watch_for_edge(edge["id"])
        return {**board_payload, "cards": cards, "edges": edges, "pulls": pulls}
