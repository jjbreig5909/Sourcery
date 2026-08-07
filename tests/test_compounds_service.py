from datetime import date

import pytest

from sourcery.case_compounds import compare_document_pages, compute_source_independence
from sourcery.compounds import CaseCompoundsService, StaleFindingRecheckError
from sourcery.corkboard import CorkboardService
from sourcery.findings import FindingService
from sourcery.models import Capture, Document, Page, Passage, Source
from sourcery.repository import Repository
from test_corkboard import _case_with_pages
from test_findings import _evidence_page


def _service(database, tmp_path):
    repository = Repository(database, base_url="http://sourcery.test")
    return repository, CaseCompoundsService(database, repository, findings_dir=tmp_path / "findings")


def test_concepts_aliases_and_members_are_idempotent_and_collisions_fail_closed(database, tmp_path):
    repository, service = _service(database, tmp_path)
    first_case = repository.create_case(name="Concept one", purpose="Fixture", research_questions=[], source_policy={})
    second_case = repository.create_case(name="Concept two", purpose="Fixture", research_questions=[], source_policy={})
    corkboard = CorkboardService(database, repository)
    first = corkboard.create_entity(case_id=first_case["id"], name="F.D.A.", entity_type="organization")
    second = corkboard.create_entity(case_id=second_case["id"], name="FDA", entity_type="organization")

    created = service.create_entity_concept(name="Food and Drug Administration", entity_type="organization", aliases=["FDA"], member_entity_ids=[first["id"], second["id"]])
    repeated = service.create_entity_concept(name="Food and Drug Administration", entity_type="organization", aliases=["FDA"], member_entity_ids=[first["id"], second["id"]])

    assert repeated["id"] == created["id"]
    assert {member["case_id"] for member in created["members"]} == {first_case["id"], second_case["id"]}
    assert service.lookup_entity_concepts("food and drug")["concepts"][0]["id"] == created["id"]
    other = service.create_entity_concept(name="Food Data Association", entity_type="organization")
    with pytest.raises(ValueError, match="Alias collision"):
        service.create_entity_concept(name="Food Data Association", entity_type="organization", aliases=["FDA"])
    assert other["id"] != created["id"]


def test_explicit_genealogy_and_pure_comparison_remain_separate(database, tmp_path):
    repository, service = _service(database, tmp_path)
    _repository, case, page_id, _ = _case_with_pages(database)
    with database.session() as session:
        original = session.get(Page, page_id).document_id
        copy = Document(id="doc_genealogy_copy", case_id=case["id"], source_id=None, capture_id=session.get(Document, original).capture_id, asset_sha256=session.get(Document, original).asset_sha256, title="Later release", status="processed")
        # A unique capture is required for the fixture's logical second Document.
        capture = Capture(id="cap_genealogy_copy", case_id=case["id"], source_id=None, url="https://example.test/later.pdf", collector="test", outcome="succeeded")
        session.add(capture); session.flush(); copy.capture_id = capture.id; session.add(copy)
    relationship = service.add_document_relationship(parent_document_id=original, child_document_id="doc_genealogy_copy", relationship_type="revision", rationale="Release notes identify this as a revision.", established_by="Jeff")
    genealogy = service.inspect_document_genealogy(original)
    comparison = compare_document_pages([{"page_number": 1, "text": "old", "search_text_source": "native"}], [{"page_number": 1, "text": "new", "search_text_source": "native"}], 1)

    assert relationship["relationship_type"] == "revision"
    assert genealogy["relationships"][0]["id"] == relationship["id"]
    assert comparison["change_count"] == 1
    assert "does not claim redaction" in comparison["qualification"]


def test_timeline_retains_page_text_source_and_provenance_with_unknown_dates(database, tmp_path):
    repository, service = _service(database, tmp_path)
    _repository, case, first_page_id, second_page_id = _case_with_pages(database)
    with database.session() as session:
        document = session.get(Document, session.get(Page, first_page_id).document_id)
        document.source_date = date(2025, 1, 2)
        second = session.get(Page, second_page_id)
        second_document = Document(id="doc_unknown_date", case_id=case["id"], source_id=None, capture_id="cap_unknown_date", asset_sha256=document.asset_sha256, title="Undated", status="processed")
        capture = Capture(id="cap_unknown_date", case_id=case["id"], source_id=None, url="https://example.test/undated.pdf", collector="test", outcome="succeeded")
        session.add(capture); session.add(second_document); session.flush()
        page = Page(id="page_unknown_date", document_id=second_document.id, page_number=1, source_label="1", text="Undated evidence", native_text="Undated evidence", search_text_source="native", quality_status="native_searchable", char_count=16)
        session.add(page); session.flush(); session.add(Passage(id="passage_unknown_date", page_id=page.id, document_id=second_document.id, case_id=case["id"], ordinal=1, text=page.text))

    timeline = service.search_timeline(case_id=case["id"], limit=10)

    assert timeline["known_source_dates"][0]["source_date"] == "2025-01-02"
    assert timeline["known_source_dates"][0]["source_url"].startswith("https://")
    assert timeline["known_source_dates"][0]["text_source"] == "native"
    assert [item["document_id"] for item in timeline["unknown_source_dates"]] == ["doc_unknown_date"]


def test_source_independence_is_qualified_not_a_verdict():
    result = compute_source_independence([{"source_id": "src_one", "publisher": "Agency", "source_url": "https://agency.gov/a", "asset_sha256": "a" * 64}])
    assert result["indicator"] == "one_source_id_observed"
    assert "not an independence verdict" in result["qualification"]


def _finding_fixture(database, tmp_path):
    repository, service = _service(database, tmp_path)
    case, page_id = _evidence_page(repository, tmp_path / "raw")
    finding = FindingService(repository, findings_dir=tmp_path / "findings").create_finding(case_id=case["id"], title="Initial", question="What happened?", status="draft", current_assessment="Initial assessment.", citations=[{"page_id": page_id, "supports": "Initial support."}], counterevidence=[], coverage_limitations="One page.", authoring_agent="test")
    return repository, service, case, page_id, finding, tmp_path / "findings" / finding["path"]


def test_finding_recheck_reject_preserves_markdown_and_accept_updates_projection(database, tmp_path):
    repository, service, _case, page_id, finding, path = _finding_fixture(database, tmp_path)
    before = path.read_text()
    proposal = service.propose_finding_recheck(finding_id=finding["id"], status="verified", assessment="Rechecked assessment.", rationale="Later evidence qualifies the prior wording.", evidence_refs=[{"page_id": page_id, "role": "limiting", "excerpt": "Supply disruptions initially drove inflation higher.", "note": "Same fixture page limits the claim."}], author="Codex")

    assert proposal["proposals"][0]["id"]
    rejected = service.decide_finding_recheck(finding_id=finding["id"], proposal_id=proposal["proposals"][0]["id"], outcome="rejected", reviewer="Jeff", decision_note="Not enough new evidence.")
    assert rejected["outcome"] == "rejected"
    assert path.read_text() == before

    accepted_proposal = service.propose_finding_recheck(finding_id=finding["id"], status="verified", assessment="Accepted recheck.", rationale="Review complete.", evidence_refs=[{"page_id": page_id, "role": "supporting", "excerpt": "Supply disruptions initially drove inflation higher.", "note": "Direct support."}], author="Codex")
    accepted = service.decide_finding_recheck(finding_id=finding["id"], proposal_id=accepted_proposal["proposals"][0]["id"], outcome="accepted", reviewer="Jeff", decision_note="Evidence checked.")
    assert accepted["applied_content_sha256"]
    assert "Accepted recheck." in path.read_text()
    assert repository.search(case_id=_case["id"], query="Accepted recheck", limit=10)


def test_finding_recheck_rejects_wrong_case_evidence_and_stale_acceptance(database, tmp_path):
    repository, service, case, page_id, finding, path = _finding_fixture(database, tmp_path)
    _other_repository, _other_case, wrong_case_page_id, _ = _case_with_pages(database)
    with pytest.raises(ValueError, match="does not belong"):
        service.propose_finding_recheck(finding_id=finding["id"], status="draft", assessment="Nope", rationale="Nope", evidence_refs=[{"page_id": wrong_case_page_id, "role": "supporting", "excerpt": "Bottlenecks and other largely transitory factors increased inflation.", "note": "Wrong Case."}], author="Codex")
    proposal = service.propose_finding_recheck(finding_id=finding["id"], status="verified", assessment="Stale", rationale="Stale", evidence_refs=[{"page_id": page_id, "role": "supporting", "excerpt": "Supply disruptions initially drove inflation higher.", "note": "Support."}], author="Codex")
    path.write_text(path.read_text() + "\nManual change.\n", encoding="utf-8")
    with pytest.raises(StaleFindingRecheckError, match="changed after"):
        service.decide_finding_recheck(finding_id=finding["id"], proposal_id=proposal["proposals"][0]["id"], outcome="accepted", reviewer="Jeff", decision_note="Too late.")
