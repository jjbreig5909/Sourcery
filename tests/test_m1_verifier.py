import importlib.util
from pathlib import Path

import pytest

from m1_fixture import (
    FDA_PAGE_ID,
    FEDERAL_REGISTER_FINDING_ID,
    FTC_PAGE_ID,
    seed_federal_register_control,
)

SCRIPT_PATH = Path("scripts/verify-m1-investigation-spine.py")
SPEC = importlib.util.spec_from_file_location("verify_m1_investigation_spine", SCRIPT_PATH)
assert SPEC and SPEC.loader
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)


class RecordingInvestigationService:
    def __init__(self):
        self.writes = []
        self.cases = {
            "case_control": {
                "id": VERIFIER.CONTROL_CASE_ID,
                "slug": VERIFIER.CONTROL_SLUG,
                "title": VERIFIER.CONTROL_TITLE,
                "purpose": VERIFIER.CONTROL_PURPOSE,
                "research_questions": VERIFIER.CONTROL_RESEARCH_QUESTIONS,
                "source_policy": VERIFIER.CONTROL_SOURCE_POLICY,
            },
            "case_disposable": {
                "id": "case_disposable",
                "slug": "m1-disposable-verification",
                "title": "Disposable M1 verification Case",
            },
            "case_normal": {
                "id": "case_normal",
                "slug": "ordinary-production-case",
                "title": "Ordinary Case that must not receive verifier writes",
            },
        }

    def get_case(self, case_id):
        if case_id == VERIFIER.CONTROL_CASE_ID:
            return self.cases["case_control"]
        return self.cases[case_id]

    def get_case_by_slug(self, slug):
        return next((case for case in self.cases.values() if case["slug"] == slug), None)

    def get_case_brief(self, case_id):
        return {
            "current_picture": [],
            "most_active_threads": [],
            "needs_you": [],
            "important_findings": [],
            "coverage": {
                "known_pages": 2,
                "searchable_pages": 2,
                "absence_qualification": "A missing match is not evidence of absence outside scope.",
            },
        }

    def list_threads(self, case_id, *, limit):
        assert limit == VERIFIER.MAX_THREADS
        return []

    def create_section(self, **kwargs):
        self.writes.append(("section", kwargs))
        return {"id": "section_disposable"}

    def create_thread(self, **kwargs):
        self.writes.append(("thread", kwargs))
        return {"thread": {"id": "thread_disposable"}, "state_change": {"id": "threadstate_disposable"}}


def test_default_m1_verifier_is_read_only_for_the_existing_control_case():
    service = RecordingInvestigationService()

    receipt = VERIFIER.verify(service=service)

    assert receipt["passed"] is True
    assert receipt["mode"] == "read_only"
    assert receipt["case"]["slug"] == VERIFIER.CONTROL_SLUG
    assert receipt["safety"]["mutated"] is False
    assert receipt["summary"]["failed"] == 0
    assert {check["status"] for check in receipt["checks"]} >= {"passed", "unverified"}
    assert service.writes == []


def test_mutating_verifier_mode_requires_explicit_opt_in_and_an_isolated_case():
    service = RecordingInvestigationService()

    with pytest.raises(AssertionError, match="requires --verification-case-id"):
        VERIFIER.verify(service=service, allow_disposable_writes=True)
    with pytest.raises(AssertionError, match="requires --allow-disposable-writes"):
        VERIFIER.verify(service=service, verification_case_id="case_disposable")
    with pytest.raises(AssertionError, match="canonical Federal Register"):
        VERIFIER.verify(
            service=service,
            allow_disposable_writes=True,
            verification_case_id="case_control",
        )
    with pytest.raises(AssertionError, match="non-disposable verification Case"):
        VERIFIER.verify(
            service=service,
            allow_disposable_writes=True,
            verification_case_id="case_normal",
        )
    assert service.writes == []

    receipt = VERIFIER.verify(
        service=service,
        allow_disposable_writes=True,
        verification_case_id="case_disposable",
    )

    assert receipt["mode"] == "disposable_write_check"
    assert receipt["target_case"]["id"] == "case_disposable"
    assert [kind for kind, _values in service.writes] == ["section", "thread"]


def test_read_only_verifier_validates_the_full_federal_register_control_without_mutation(database, tmp_path):
    findings_dir = tmp_path / "findings"
    context = seed_federal_register_control(database, findings_dir=findings_dir)
    thread = context.service.create_thread(
        case_id=context.case_id,
        title=VERIFIER.CONTROL_M1_THREAD["title"],
        inquiry=VERIFIER.CONTROL_M1_THREAD["inquiry"],
        actor="m1-verifier-test",
    )["thread"]
    current_read = context.service.append_current_read(
        thread_id=thread["id"],
        expected_revision_number=0,
        assessment="The two exact Federal Register Pages provide the bounded current read.",
        uncertainty_summary="The fixture does not classify every agency action.",
        next_move="Inspect the preserved Lightbox references.",
        change_reason="Create the explicit verifier control flow.",
        authoring_actor="m1-verifier-test",
        references=[
            {"page_id": FDA_PAGE_ID, "note": "FDA Page."},
            {"page_id": FTC_PAGE_ID, "note": "FTC Page."},
        ],
    )
    resolution = context.service.accept_resolution(
        thread_id=thread["id"],
        expected_state="active",
        basis_current_read_id=current_read["id"],
        statement="The two exact examples support the bounded control answer.",
        stop_reason="The test control's narrow question is answered by exact Pages.",
        accepted_by="m1-verifier-test",
    )["resolution"]
    contribution = context.service.add_finding_contribution(
        finding_id=FEDERAL_REGISTER_FINDING_ID,
        thread_id=thread["id"],
        resolution_id=resolution["id"],
        contribution_note="Explicit M1 control lineage.",
        created_by="m1-verifier-test",
    )[0]
    before_thread = context.service.get_thread(thread["id"])
    before_lineage = context.service.get_finding_contributions(FEDERAL_REGISTER_FINDING_ID)

    receipt = VERIFIER.verify(service=context.service, findings_dir=findings_dir)

    by_name = {check["name"]: check for check in receipt["checks"]}
    expected_passed = {
        "control_case_id",
        "control_case_slug",
        "control_case_title",
        "control_case_purpose",
        "control_case_research_questions",
        "control_case_source_policy",
        f"control_page_{FDA_PAGE_ID}",
        f"control_page_{FTC_PAGE_ID}",
        "control_search_FDA lifecycle guidance",
        "control_search_FTC automated-compliance evidence",
        "control_finding_cache",
        "control_finding_file",
        "control_coverage",
        "control_m1_flow",
        "legacy_conversion_signatures",
        "legacy_receipt_job",
        "legacy_receipt_pull",
        "legacy_receipt_watch",
        "legacy_receipt_watch_run",
        "legacy_receipt_feed",
        "legacy_receipt_scout",
        "legacy_receipt_corkboard",
        "legacy_receipt_edge_review",
        "legacy_receipt_finding_review",
        "legacy_receipt_processing",
    }

    assert receipt["mode"] == "read_only"
    assert receipt["passed"] is True
    assert receipt["summary"]["failed"] == 0
    assert {name for name in expected_passed if by_name[name]["status"] == "passed"} == expected_passed
    assert contribution["id"] in {
        item["id"] for item in context.service.get_finding_contributions(FEDERAL_REGISTER_FINDING_ID)["contributions"]
    }
    assert context.service.get_thread(thread["id"]) == before_thread
    assert context.service.get_finding_contributions(FEDERAL_REGISTER_FINDING_ID) == before_lineage


def test_read_only_verifier_reports_a_canonical_finding_file_mismatch_without_writing_database(database, tmp_path):
    findings_dir = tmp_path / "findings"
    context = seed_federal_register_control(database, findings_dir=findings_dir)
    finding_file = findings_dir / VERIFIER.CONTROL_FINDING_PATH
    before_finding = context.service.get_finding_contributions(FEDERAL_REGISTER_FINDING_ID)["finding"]
    finding_file.write_text("# Tampered fixture Finding\n", encoding="utf-8")

    receipt = VERIFIER.verify(service=context.service, findings_dir=findings_dir)
    by_name = {check["name"]: check for check in receipt["checks"]}

    assert receipt["passed"] is False
    assert by_name["control_finding_file"]["status"] == "failed"
    assert context.service.get_finding_contributions(FEDERAL_REGISTER_FINDING_ID)["finding"] == before_finding
