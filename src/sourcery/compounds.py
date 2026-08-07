"""Explicit M3 cross-Case structure and human-gated Finding rechecks."""

from datetime import date, timezone
from hashlib import sha256
import os
from pathlib import Path
import tempfile

import yaml
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert

from sourcery.case_compounds import (
    compare_document_pages,
    compute_source_independence,
    normalize_entity_alias,
    normalize_entity_name,
    order_timeline_results,
)
from sourcery.edge_review import EVIDENCE_ROLES, normalize_excerpt, required_text
from sourcery.findings import ALLOWED_STATUSES, _render_markdown
from sourcery.ids import new_id
from sourcery.models import (
    Capture,
    Case,
    Document,
    DocumentRelationship,
    Entity,
    EntityAlias,
    EntityConcept,
    EntityConceptMember,
    Finding,
    FindingRecheckDecision,
    FindingRecheckEvidenceRef,
    FindingRecheckProposal,
    Page,
    Passage,
    Source,
    utcnow,
)


RELATIONSHIP_TYPES = {"revision", "redaction_release", "supersedes", "duplicate_expression"}


def _iso(value):
    return value.astimezone(timezone.utc).isoformat() if value else None


def _sha(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _limit(value, maximum):
    return min(max(int(value), 1), maximum)


def _optional_date(value, label):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be an ISO date") from error


def _replace_file(path: Path, content: str) -> None:
    temporary_path = None
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.stem}-",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary.write(content)
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, path)
        os.chmod(path, 0o644)
        temporary_path = None
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


class StaleFindingRecheckError(ValueError):
    pass


class CaseCompoundsService:
    def __init__(self, database, repository, *, findings_dir):
        self.database = database
        self.repository = repository
        self.findings_dir = Path(findings_dir)

    def create_entity_concept(self, *, name, entity_type, aliases=(), member_entity_ids=()):
        normalized = normalize_entity_name(name)
        entity_type = required_text(entity_type, "Entity type", 80)
        aliases = list(aliases)
        member_entity_ids = list(member_entity_ids)
        if len(aliases) > 50 or len(member_entity_ids) > 100:
            raise ValueError("Entity concept aliases or members exceed the bounded request")
        with self.database.session() as session:
            inserted_id = session.scalar(
                insert(EntityConcept)
                .values(
                    id=new_id("concept"),
                    name=name.strip(),
                    normalized_name=normalized,
                    entity_type=entity_type,
                    created_at=utcnow(),
                )
                .on_conflict_do_nothing(index_elements=[EntityConcept.normalized_name, EntityConcept.entity_type])
                .returning(EntityConcept.id)
            )
            concept = session.get(EntityConcept, inserted_id) if inserted_id else session.scalar(
                select(EntityConcept).where(
                    EntityConcept.normalized_name == normalized,
                    EntityConcept.entity_type == entity_type,
                )
            )
            for alias in aliases:
                self._add_alias(session, concept, alias)
            for entity_id in member_entity_ids:
                entity = session.get(Entity, entity_id)
                if entity is None or entity.entity_type != entity_type:
                    raise ValueError("Entity member must exist and have the concept type")
                inserted_member = session.scalar(
                    insert(EntityConceptMember)
                    .values(
                        id=new_id("conceptmember"),
                        concept_id=concept.id,
                        entity_id=entity_id,
                        created_at=utcnow(),
                    )
                    .on_conflict_do_nothing(index_elements=[EntityConceptMember.entity_id])
                    .returning(EntityConceptMember.id)
                )
                if inserted_member is None:
                    member = session.scalar(
                        select(EntityConceptMember).where(EntityConceptMember.entity_id == entity_id)
                    )
                    if member.concept_id != concept.id:
                        raise ValueError("Entity already belongs to another concept")
            session.flush()
            return self._concept(session, concept)

    def _add_alias(self, session, concept, alias):
        normalized = normalize_entity_alias(alias)
        inserted_id = session.scalar(
            insert(EntityAlias)
            .values(
                id=new_id("alias"),
                concept_id=concept.id,
                alias=alias.strip(),
                normalized_alias=normalized,
                entity_type=concept.entity_type,
                created_at=utcnow(),
            )
            .on_conflict_do_nothing(index_elements=[EntityAlias.normalized_alias, EntityAlias.entity_type])
            .returning(EntityAlias.id)
        )
        if inserted_id is None:
            existing = session.scalar(
                select(EntityAlias).where(
                    EntityAlias.normalized_alias == normalized,
                    EntityAlias.entity_type == concept.entity_type,
                )
            )
            if existing.concept_id != concept.id:
                raise ValueError("Alias collision for this entity type")

    def _concept(self, session, concept):
        members = session.execute(
            select(Entity, Case)
            .join(EntityConceptMember, EntityConceptMember.entity_id == Entity.id)
            .join(Case, Case.id == Entity.case_id)
            .where(EntityConceptMember.concept_id == concept.id)
            .order_by(Case.name, Entity.name)
        ).all()
        aliases = session.scalars(
            select(EntityAlias)
            .where(EntityAlias.concept_id == concept.id)
            .order_by(EntityAlias.normalized_alias)
        ).all()
        return {
            "id": concept.id,
            "name": concept.name,
            "normalized_name": concept.normalized_name,
            "entity_type": concept.entity_type,
            "aliases": [{"id": item.id, "alias": item.alias} for item in aliases],
            "members": [
                {"entity_id": entity.id, "name": entity.name, "case_id": case.id, "case_name": case.name}
                for entity, case in members
            ],
        }

    def lookup_entity_concepts(self, query, *, entity_type=None, limit=20):
        normalized = normalize_entity_name(query)
        with self.database.session() as session:
            alias_matches = select(EntityAlias.concept_id).where(
                EntityAlias.normalized_alias.contains(normalized, autoescape=True)
            )
            statement = select(EntityConcept).where(
                or_(
                    EntityConcept.normalized_name.contains(normalized, autoescape=True),
                    EntityConcept.id.in_(alias_matches),
                )
            )
            if entity_type:
                statement = statement.where(EntityConcept.entity_type == entity_type)
            concepts = session.scalars(
                statement.order_by(EntityConcept.normalized_name).limit(_limit(limit, 20))
            ).all()
            return {
                "lookup_scope": "curated_cross_case_entity_concepts",
                "concepts": [self._concept(session, item) for item in concepts],
            }

    def add_document_relationship(
        self, *, parent_document_id, child_document_id, relationship_type, rationale, established_by
    ):
        if relationship_type not in RELATIONSHIP_TYPES:
            raise ValueError("Unsupported document relationship type")
        if parent_document_id == child_document_id:
            raise ValueError("Document relationship requires distinct Documents")
        with self.database.session() as session:
            if session.get(Document, parent_document_id) is None or session.get(Document, child_document_id) is None:
                raise ValueError("Unknown Document")
            inserted_id = session.scalar(
                insert(DocumentRelationship)
                .values(
                    id=new_id("docrel"),
                    parent_document_id=parent_document_id,
                    child_document_id=child_document_id,
                    relationship_type=relationship_type,
                    rationale=required_text(rationale, "Rationale"),
                    established_by=required_text(established_by, "Established by", 200),
                    created_at=utcnow(),
                )
                .on_conflict_do_nothing(
                    index_elements=[
                        DocumentRelationship.parent_document_id,
                        DocumentRelationship.child_document_id,
                        DocumentRelationship.relationship_type,
                    ]
                )
                .returning(DocumentRelationship.id)
            )
            row = session.get(DocumentRelationship, inserted_id) if inserted_id else session.scalar(
                select(DocumentRelationship).where(
                    DocumentRelationship.parent_document_id == parent_document_id,
                    DocumentRelationship.child_document_id == child_document_id,
                    DocumentRelationship.relationship_type == relationship_type,
                )
            )
            return self._relationship(row)

    @staticmethod
    def _relationship(row):
        return {
            "id": row.id,
            "parent_document_id": row.parent_document_id,
            "child_document_id": row.child_document_id,
            "relationship_type": row.relationship_type,
            "rationale": row.rationale,
            "established_by": row.established_by,
            "created_at": _iso(row.created_at),
        }

    def inspect_document_genealogy(self, document_id):
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                return None
            rows = session.scalars(
                select(DocumentRelationship)
                .where(
                    or_(
                        DocumentRelationship.parent_document_id == document_id,
                        DocumentRelationship.child_document_id == document_id,
                    )
                )
                .order_by(DocumentRelationship.created_at, DocumentRelationship.id)
            ).all()
            duplicates = session.scalars(
                select(Document)
                .where(Document.asset_sha256 == document.asset_sha256, Document.id != document_id)
                .order_by(Document.id)
                .limit(100)
            ).all()
            return {
                "document_id": document_id,
                "relationships": [self._relationship(row) for row in rows],
                "shared_asset_duplicates": [item.id for item in duplicates],
                "qualification": (
                    "Relationships are explicit receipts; shared Asset hashes do not establish source independence."
                ),
            }

    def compare_documents(self, old_document_id, new_document_id, *, max_changes=100):
        with self.database.session() as session:
            documents = {
                item.id: item
                for item in session.scalars(
                    select(Document).where(Document.id.in_([old_document_id, new_document_id]))
                ).all()
            }
            if len(documents) != 2:
                raise ValueError("Both Documents must exist")
            projections = {}
            for document_id in (old_document_id, new_document_id):
                pages = session.scalars(
                    select(Page).where(Page.document_id == document_id).order_by(Page.page_number)
                ).all()
                projections[document_id] = [
                    {
                        "page_number": page.page_number,
                        "text": page.text,
                        "search_text_source": page.search_text_source,
                    }
                    for page in pages
                    if page.search_text_source in {"native", "ocr"}
                ]
        return {
            "old_document_id": old_document_id,
            "new_document_id": new_document_id,
            **compare_document_pages(
                projections[old_document_id], projections[new_document_id], max_changes=_limit(max_changes, 1000)
            ),
        }

    def inspect_source_independence(self, page_ids):
        page_ids = list(dict.fromkeys(page_ids))
        if not 1 <= len(page_ids) <= 100:
            raise ValueError("Source-independence inspection requires 1 to 100 unique Pages")
        with self.database.session() as session:
            rows = session.execute(
                select(Page, Document, Capture, Source)
                .join(Document, Document.id == Page.document_id)
                .join(Capture, Capture.id == Document.capture_id)
                .outerjoin(Source, Source.id == Document.source_id)
                .where(Page.id.in_(page_ids))
            ).all()
            if len(rows) != len(page_ids):
                raise ValueError("At least one source-independence Page is unknown")
            citations = [
                {
                    "source_id": source.id if source else None,
                    "publisher": source.publisher if source else None,
                    "source_url": capture.url,
                    "asset_sha256": document.asset_sha256,
                }
                for _page, document, capture, source in rows
            ]
        return {"page_ids": page_ids, **compute_source_independence(citations)}

    def search_timeline(
        self,
        *,
        case_id=None,
        entity_concept_id=None,
        query=None,
        start_date=None,
        end_date=None,
        limit=100,
    ):
        bounded_limit = _limit(limit, 1000)
        start = _optional_date(start_date, "Timeline start_date")
        end = _optional_date(end_date, "Timeline end_date")
        if start and end and start > end:
            raise ValueError("Timeline date window is reversed")
        with self.database.session() as session:
            statement = (
                select(Passage, Page, Document, Capture, Source)
                .join(Page, Page.id == Passage.page_id)
                .join(Document, Document.id == Passage.document_id)
                .join(Capture, Capture.id == Document.capture_id)
                .outerjoin(Source, Source.id == Document.source_id)
                .where(Page.quality_status.in_(("native_searchable", "ocr_searchable")))
            )
            if case_id:
                if session.get(Case, case_id) is None:
                    raise ValueError(f"Unknown Case: {case_id}")
                statement = statement.where(Document.case_id == case_id)
            if start:
                statement = statement.where(Document.source_date >= start)
            if end:
                statement = statement.where(Document.source_date <= end)
            if query:
                normalized_query = required_text(query, "Timeline query", 500)
                statement = statement.where(
                    Passage.search_vector.op("@@")(func.websearch_to_tsquery("english", normalized_query))
                )
            if entity_concept_id:
                concept = session.get(EntityConcept, entity_concept_id)
                if concept is None:
                    raise ValueError(f"Unknown entity concept: {entity_concept_id}")
                aliases = session.scalars(
                    select(EntityAlias.alias).where(EntityAlias.concept_id == concept.id)
                ).all()
                terms = [concept.name, *aliases]
                statement = statement.where(or_(*[Passage.text.contains(term, autoescape=True) for term in terms]))
            rows = session.execute(
                statement.order_by(Document.source_date.nulls_last(), Document.id, Page.page_number)
                .limit(bounded_limit)
            ).all()
            items = [
                {
                    "passage_id": passage.id,
                    "page_id": page.id,
                    "document_id": document.id,
                    "document_title": document.title,
                    "page_number": page.page_number,
                    "source_date": document.source_date.isoformat() if document.source_date else None,
                    "source_id": source.id if source else None,
                    "publisher": source.publisher if source else None,
                    "source_url": capture.url,
                    "asset_sha256": document.asset_sha256,
                    "text": passage.text[:1200],
                    "text_source": page.search_text_source,
                    "lightbox_url": f"{self.repository.base_url}/lightbox/pages/{page.id}",
                }
                for passage, page, document, capture, source in rows
            ]
        return order_timeline_results(items, max_results=bounded_limit)

    def propose_finding_recheck(
        self, *, finding_id, status, assessment, rationale, evidence_refs, author, authoring_model=None
    ):
        if status not in ALLOWED_STATUSES:
            raise ValueError("Unsupported Finding status")
        evidence_refs = list(evidence_refs)
        if not 1 <= len(evidence_refs) <= 20:
            raise ValueError("Finding recheck requires 1 to 20 evidence references")
        with self.database.session() as session:
            finding = session.get(Finding, finding_id)
            if finding is None:
                raise ValueError(f"Unknown Finding: {finding_id}")
            proposal = FindingRecheckProposal(
                id=new_id("findingproposal"),
                finding_id=finding.id,
                base_content_sha256=_sha(finding.content),
                base_updated_at=finding.updated_at,
                proposed_status=status,
                proposed_assessment=required_text(assessment, "Assessment"),
                rationale=required_text(rationale, "Rationale"),
                authoring_agent=required_text(author, "Author", 200),
                authoring_model=required_text(authoring_model, "Authoring model", 200) if authoring_model else None,
            )
            session.add(proposal)
            session.flush()
            seen = set()
            for raw in evidence_refs:
                page = session.get(Page, raw.get("page_id"))
                document = session.get(Document, page.document_id) if page else None
                if page is None or document.case_id != finding.case_id:
                    raise ValueError("Evidence Page does not belong to the Finding Case")
                role = raw.get("role")
                if role not in EVIDENCE_ROLES:
                    raise ValueError("Unsupported evidence role")
                excerpt = normalize_excerpt(raw.get("excerpt", ""))
                note = required_text(raw.get("note", ""), "Evidence note")
                if not excerpt or excerpt not in normalize_excerpt(page.text):
                    raise ValueError("Evidence excerpt does not occur on the cited Page")
                key = (page.id, role, excerpt)
                if key in seen:
                    raise ValueError("Finding recheck evidence references must be unique")
                seen.add(key)
                session.add(
                    FindingRecheckEvidenceRef(
                        id=new_id("findingevidence"),
                        proposal_id=proposal.id,
                        page_id=page.id,
                        role=role,
                        excerpt=excerpt,
                        note=note,
                    )
                )
            session.flush()
            return {
                "finding_id": finding_id,
                "current_content_sha256": _sha(finding.content),
                "proposals": [self._proposal(session, proposal)],
            }

    def get_finding_recheck(self, finding_id, proposal_id=None):
        with self.database.session() as session:
            finding = session.get(Finding, finding_id)
            if finding is None:
                raise ValueError(f"Unknown Finding: {finding_id}")
            statement = select(FindingRecheckProposal).where(FindingRecheckProposal.finding_id == finding_id)
            if proposal_id:
                statement = statement.where(FindingRecheckProposal.id == proposal_id)
            proposals = session.scalars(
                statement.order_by(FindingRecheckProposal.created_at, FindingRecheckProposal.id).limit(50)
            ).all()
            return {
                "finding_id": finding_id,
                "current_content_sha256": _sha(finding.content),
                "proposals": [self._proposal(session, proposal) for proposal in proposals],
            }

    def _proposal(self, session, proposal):
        refs = session.scalars(
            select(FindingRecheckEvidenceRef)
            .where(FindingRecheckEvidenceRef.proposal_id == proposal.id)
            .order_by(FindingRecheckEvidenceRef.created_at, FindingRecheckEvidenceRef.id)
        ).all()
        decision = session.scalar(
            select(FindingRecheckDecision).where(FindingRecheckDecision.proposal_id == proposal.id)
        )
        return {
            "id": proposal.id,
            "base_content_sha256": proposal.base_content_sha256,
            "base_updated_at": _iso(proposal.base_updated_at),
            "proposed_status": proposal.proposed_status,
            "proposed_assessment": proposal.proposed_assessment,
            "rationale": proposal.rationale,
            "author": proposal.authoring_agent,
            "evidence_refs": [
                {
                    "page_id": ref.page_id,
                    "role": ref.role,
                    "excerpt": ref.excerpt,
                    "note": ref.note,
                    "lightbox_url": f"{self.repository.base_url}/lightbox/pages/{ref.page_id}",
                }
                for ref in refs
            ],
            "decision": (
                {
                    "outcome": decision.outcome,
                    "reviewer": decision.reviewer,
                    "decision_note": decision.decision_note,
                    "applied_content_sha256": decision.applied_content_sha256,
                    "applied_updated_at": _iso(decision.applied_updated_at),
                }
                if decision
                else None
            ),
        }

    def decide_finding_recheck(self, *, finding_id, proposal_id, outcome, reviewer, decision_note):
        if outcome not in {"accepted", "rejected"}:
            raise ValueError("Unsupported decision outcome")
        reviewer = required_text(reviewer, "Reviewer", 200)
        decision_note = required_text(decision_note, "Decision note")
        replaced_path = None
        original_content = None
        try:
            with self.database.session() as session:
                proposal = session.scalar(
                    select(FindingRecheckProposal)
                    .where(FindingRecheckProposal.id == proposal_id)
                    .with_for_update()
                )
                finding = session.scalar(select(Finding).where(Finding.id == finding_id).with_for_update())
                if proposal is None or finding is None or proposal.finding_id != finding.id:
                    raise ValueError("Proposal does not belong to the Finding")
                existing_decision = session.scalar(
                    select(FindingRecheckDecision).where(FindingRecheckDecision.proposal_id == proposal.id)
                )
                if existing_decision is not None:
                    raise ValueError("Proposal already has a decision")
                now = utcnow()
                applied_hash = None
                if outcome == "accepted":
                    path = (self.findings_dir / finding.path).resolve()
                    findings_root = self.findings_dir.resolve()
                    if not path.is_relative_to(findings_root) or not path.is_file():
                        raise ValueError("Canonical Finding Markdown is unavailable")
                    current = path.read_text(encoding="utf-8")
                    if _sha(current) != proposal.base_content_sha256 or finding.updated_at != proposal.base_updated_at:
                        raise StaleFindingRecheckError(
                            "Finding changed after this proposal; submit a replacement proposal"
                        )
                    parts = current.split("---", 2)
                    if len(parts) != 3:
                        raise ValueError("Canonical Finding Markdown front matter is invalid")
                    front = yaml.safe_load(parts[1])
                    if not isinstance(front, dict) or front.get("id") != finding.id:
                        raise ValueError("Canonical Finding Markdown identity is invalid")
                    front["status"] = proposal.proposed_status
                    front["updated"] = _iso(now)
                    citations = list(finding.citations)
                    citation_keys = {(item.get("page_id"), item.get("supports")) for item in citations}
                    refs = session.scalars(
                        select(FindingRecheckEvidenceRef).where(
                            FindingRecheckEvidenceRef.proposal_id == proposal.id
                        )
                    ).all()
                    for ref in refs:
                        page = self.repository.get_page(ref.page_id)
                        citation = {
                            "page_id": ref.page_id,
                            "supports": ref.note,
                            "role": ref.role,
                            "excerpt": ref.excerpt,
                            "document_id": page["document_id"],
                            "document_title": page["document_title"],
                            "page_number": page["page_number"],
                            "asset_sha256": page["asset_sha256"],
                            "lightbox_url": page["lightbox_url"],
                            "source_url": page["source_url"],
                        }
                        key = (citation["page_id"], citation["supports"])
                        if key not in citation_keys:
                            citations.append(citation)
                            citation_keys.add(key)
                    front["citations"] = citations
                    replacement = _render_markdown(
                        front_matter=front,
                        title=finding.title,
                        question=finding.question,
                        assessment=proposal.proposed_assessment,
                        citations=citations,
                        counterevidence=finding.counterevidence,
                        coverage_limitations=finding.coverage_limitations,
                    )
                    original_content = current
                    replaced_path = path
                    _replace_file(path, replacement)
                    applied_hash = _sha(replacement)
                    finding.status = proposal.proposed_status
                    finding.current_assessment = proposal.proposed_assessment
                    finding.content = replacement
                    finding.citations = citations
                    finding.updated_at = now
                decision = FindingRecheckDecision(
                    id=new_id("findingdecision"),
                    proposal_id=proposal.id,
                    outcome=outcome,
                    reviewer=reviewer,
                    decision_note=decision_note,
                    applied_content_sha256=applied_hash,
                    applied_updated_at=now if outcome == "accepted" else None,
                )
                session.add(decision)
                session.flush()
                result = {
                    "finding_id": finding_id,
                    "proposal_id": proposal_id,
                    "outcome": outcome,
                    "applied_content_sha256": applied_hash,
                    "applied_updated_at": _iso(decision.applied_updated_at),
                }
            return result
        except Exception:
            if replaced_path is not None and original_content is not None:
                _replace_file(replaced_path, original_content)
            raise
