"""Small, isolated evidence fixtures shared by M1 tests."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from sourcery.investigations import InvestigationService
from sourcery.models import (
    Asset,
    Capture,
    Case,
    CollectionProposal,
    Corkboard,
    CorkboardCard,
    CorkboardEdge,
    EdgeEvidenceRef,
    EdgeRevisionDecision,
    EdgeRevisionProposal,
    Document,
    Finding,
    FindingRecheckDecision,
    FindingRecheckEvidenceRef,
    FindingRecheckProposal,
    Job,
    Page,
    Passage,
    ProcessingRun,
    Source,
    SourceFeed,
    SourceScoutWatch,
    ThreadPull,
    ThreadWatch,
    ThreadWatchRun,
)
from sourcery.repository import Repository


def _add_evidence(session, *, case_id: str, suffix: str, asset_sha256: str, page_id: str, finding_id: str):
    source = Source(
        id=f"source_m1_{suffix}",
        case_id=case_id,
        name=f"M1 source {suffix}",
        publisher="M1 fixture publisher",
        source_page_url=f"https://{suffix}.example.test/source",
    )
    asset = Asset(
        sha256=asset_sha256,
        byte_size=42,
        media_type="application/pdf",
        storage_path=f"sha256/{asset_sha256[:2]}/{asset_sha256[2:4]}/{asset_sha256}.pdf",
    )
    capture = Capture(
        id=f"capture_m1_{suffix}",
        case_id=case_id,
        source_id=source.id,
        url=f"https://{suffix}.example.test/evidence.pdf",
        collector="m1-test",
        outcome="succeeded",
        completed_at=datetime(2026, 8, 20, tzinfo=timezone.utc),
    )
    document = Document(
        id=f"document_m1_{suffix}",
        case_id=case_id,
        source_id=source.id,
        capture_id=capture.id,
        asset_sha256=asset.sha256,
        title=f"M1 evidence {suffix}",
        status="processed",
        page_count=1,
    )
    page = Page(
        id=page_id,
        document_id=document.id,
        page_number=1,
        source_label="1",
        text=f"M1 evidence for {suffix}.",
        native_text=f"M1 evidence for {suffix}.",
        search_text_source="native",
        quality_status="native_searchable",
        char_count=24,
    )
    finding = Finding(
        id=finding_id,
        case_id=case_id,
        title=f"M1 finding {suffix}",
        question=f"What does M1 evidence {suffix} show?",
        status="verified",
        current_assessment=f"M1 assessment for {suffix}.",
        content=f"# M1 finding {suffix}\n\nCanonical fixture narrative.\n",
        path=f"cases/{suffix}/findings/{finding_id}.md",
        citations=[{"page_id": page.id, "supports": "Fixture support."}],
        counterevidence=[],
        coverage_limitations="One fixture page.",
        authoring_agent="m1-test",
    )
    session.add_all((source, asset))
    session.flush()
    session.add(capture)
    session.flush()
    session.add(document)
    session.flush()
    session.add_all((page, finding))
    session.flush()
    return SimpleNamespace(source=source, asset=asset, capture=capture, document=document, page=page, finding=finding)


def build_m1_context(database, *, base_url="http://testserver", canonical_file: Path | None = None):
    """Create two Cases with exact Page/Finding ownership boundaries."""
    repository = Repository(database, base_url=base_url)
    primary = repository.create_case(
        name="M1 Primary Case",
        purpose="Exercise bounded Investigation Spine transactions.",
        research_questions=["What does the first M1 case show?"],
        source_policy={"approved_hosts": ["primary.example.test"]},
    )
    other = repository.create_case(
        name="M1 Other Case",
        purpose="Exercise same-Case rejection.",
        research_questions=[],
        source_policy={"approved_hosts": ["other.example.test"]},
    )
    with database.session() as session:
        primary_evidence = _add_evidence(
            session,
            case_id=primary["id"],
            suffix="primary",
            asset_sha256="a" * 64,
            page_id="page_m1_primary",
            finding_id="finding_m1_primary",
        )
        other_evidence = _add_evidence(
            session,
            case_id=other["id"],
            suffix="other",
            asset_sha256="b" * 64,
            page_id="page_m1_other",
            finding_id="finding_m1_other",
        )
        if canonical_file is not None:
            primary_evidence.finding.path = str(canonical_file.name)
            primary_evidence.finding.content = canonical_file.read_text(encoding="utf-8")
            session.flush()
    return SimpleNamespace(
        database=database,
        repository=repository,
        service=InvestigationService(database, repository),
        primary=primary,
        other=other,
        primary_evidence=primary_evidence,
        other_evidence=other_evidence,
    )


FEDERAL_REGISTER_CASE_ID = "case_1417c35c-b346-4ecc-96f5-7ab7b9aa8c0c"
FEDERAL_REGISTER_SLUG = "federal-register-opening-2025"
FEDERAL_REGISTER_FINDING_ID = "finding_d8dc414f-b7e8-4855-8fc8-bfdd3d7b71e1"
FDA_PAGE_ID = "page_b38c3f94-5b00-44ea-afd0-a13cf44fe7e8"
FTC_PAGE_ID = "page_40931573-c46a-4b5c-b35a-89d039b574c3"
FDA_ASSET_SHA256 = "10d9160931ca95185fe9de1f4897e531f63fd56b7f3c2773ca2b646089573464"
FTC_ASSET_SHA256 = "f33e2668f00a3b2e3ed3b83cfe7bf77873c96859264b7954bd8ad3da9180e647"
FDA_DOCUMENT_ID = "doc_fba92193-c348-4a9c-bcf3-160afb28547a"
FTC_DOCUMENT_ID = "doc_080a5282-d8c2-4a93-966a-90d3b23e77fd"
FEDERAL_REGISTER_CASE_TITLE = "Federal Register — Opening 2025"
FEDERAL_REGISTER_CASE_PURPOSE = (
    "Build a restart-safe primary-source corpus of the first 1,000 Federal Register documents "
    "published in 2025."
)
FEDERAL_REGISTER_RESEARCH_QUESTIONS = [
    "Which agencies and regulatory topics dominated the opening weeks of 2025?",
    "What rules, proposed rules, and notices reveal policy changes already underway at the start of the year?",
]
FEDERAL_REGISTER_SOURCE_POLICY = {
    "approved_hosts": ["www.federalregister.gov", "www.govinfo.gov"]
}
FEDERAL_REGISTER_SOURCE_ID = "source_federal_register_control"
FEDERAL_REGISTER_LEGACY_RECEIPT_IDS = {
    "processing_run": "run_federal_register_control",
    "corkboard": "corkboard_federal_register_control",
    "edge": "edge_federal_register_control",
    "edge_proposal": "edgeproposal_federal_register_control",
    "edge_decision": "edgedecision_federal_register_control",
    "thread_pull": "threadpull_federal_register_control",
    "thread_watch": "threadwatch_federal_register_control",
    "thread_watch_run": "threadwatchrun_federal_register_control",
    "source_feed": "feed_federal_register_control",
    "scout_watch": "scoutwatch_federal_register_control",
    "collection_proposal": "collectionproposal_federal_register_control",
    "job": "job_federal_register_control",
    "finding_recheck_proposal": "findingrecheck_federal_register_control",
    "finding_recheck_decision": "findingrecheckdecision_federal_register_control",
}


def _seed_federal_register_legacy_receipts(
    session,
    *,
    case: Case,
    source: Source,
    pages: list[Page],
    finding: Finding,
    captured_at: datetime,
) -> None:
    """Populate representative pre-M1 durable-work receipts for preservation tests.

    These rows deliberately use legacy tables only.  They make the migration
    and end-to-end gates prove that M1 does not reinterpret historical work.
    """
    fda_page, ftc_page = pages
    ids = FEDERAL_REGISTER_LEGACY_RECEIPT_IDS
    session.add_all(
        (
            Passage(
                id="passage_fda_ai_guidance",
                page_id=fda_page.id,
                document_id=fda_page.document_id,
                case_id=case.id,
                ordinal=1,
                text=fda_page.text,
            ),
            Passage(
                id="passage_ftc_accessibe",
                page_id=ftc_page.id,
                document_id=ftc_page.document_id,
                case_id=case.id,
                ordinal=1,
                text=ftc_page.text,
            ),
            ProcessingRun(
                id=ids["processing_run"],
                document_id=fda_page.document_id,
                page_id=fda_page.id,
                tool="pypdf",
                version="6.14.2",
                configuration={"fixture": "federal-register-control"},
                metrics={"characters": len(fda_page.text)},
                artifacts={},
                outcome="succeeded",
                warnings=[],
                started_at=captured_at,
                completed_at=captured_at,
            ),
        )
    )
    session.flush()

    board = Corkboard(
        id=ids["corkboard"],
        case_id=case.id,
        name="Federal Register control board",
        purpose="Preserve a reviewed legacy Corkboard receipt through M1.",
        created_at=captured_at,
    )
    fda_card = CorkboardCard(
        id="card_federal_register_fda",
        corkboard_id=board.id,
        card_type="page",
        page_id=fda_page.id,
        entity_id=None,
        note="FDA lifecycle guidance.",
        x=10,
        y=20,
        created_at=captured_at,
    )
    ftc_card = CorkboardCard(
        id="card_federal_register_ftc",
        corkboard_id=board.id,
        card_type="page",
        page_id=ftc_page.id,
        entity_id=None,
        note="FTC enforcement example.",
        x=30,
        y=40,
        created_at=captured_at,
    )
    session.add_all((board, fda_card, ftc_card))
    session.flush()
    edge = CorkboardEdge(
        id=ids["edge"],
        corkboard_id=board.id,
        source_card_id=fda_card.id,
        target_card_id=ftc_card.id,
        relationship="The two records show complementary federal AI-risk activity.",
        status="hypothesis",
        style="red_string",
        version=1,
        created_at=captured_at,
        updated_at=captured_at,
    )
    session.add(edge)
    session.flush()
    edge_proposal = EdgeRevisionProposal(
        id=ids["edge_proposal"],
        edge_id=edge.id,
        base_version=1,
        base_relationship=edge.relationship,
        base_status="hypothesis",
        base_style="red_string",
        proposed_relationship=edge.relationship,
        proposed_status="hypothesis",
        proposed_style="red_string",
        rationale="The legacy control keeps this as a hypothesis receipt.",
        inference="The records may be complementary examples, not a universal classification.",
        authoring_agent="federal-register-control-fixture",
        authoring_model=None,
        created_at=captured_at,
    )
    session.add(edge_proposal)
    session.flush()
    session.add_all(
        (
            EdgeEvidenceRef(
                id="edgeevidence_federal_register_control",
                proposal_id=edge_proposal.id,
                page_id=fda_page.id,
                role="supporting",
                excerpt="FDA announced draft lifecycle and marketing-submission recommendations",
                note="Exact legacy Page evidence.",
                created_at=captured_at,
            ),
            EdgeRevisionDecision(
                id=ids["edge_decision"],
                proposal_id=edge_proposal.id,
                outcome="rejected",
                reviewer="federal-register-control-fixture",
                decision_note="Keep the relationship as an inspectable legacy hypothesis.",
                observed_version=1,
                observed_relationship=edge.relationship,
                observed_status="hypothesis",
                observed_style="red_string",
                applied_relationship=None,
                applied_status=None,
                applied_style=None,
                applied_rationale=None,
                applied_inference=None,
                applied_version=None,
                created_at=captured_at,
            ),
            ThreadPull(
                id=ids["thread_pull"],
                corkboard_id=board.id,
                edge_id=edge.id,
                question="How do the two legacy examples relate?",
                queries=["FDA AI lifecycle", "FTC automated accessibility"],
                result_limit=5,
                results=[{"page_id": fda_page.id}, {"page_id": ftc_page.id}],
                result_page_ids=[fda_page.id, ftc_page.id],
                status="completed",
                created_at=captured_at,
            ),
            ThreadWatch(
                id=ids["thread_watch"],
                edge_id=edge.id,
                description="Watch the legacy AI-risk hypothesis for new evidence.",
                queries=["AI risk", "automated compliance"],
                result_limit=5,
                enabled=True,
                created_at=captured_at,
                updated_at=captured_at,
            ),
        )
    )
    session.flush()
    watch = session.get(ThreadWatch, ids["thread_watch"])
    session.add_all(
        (
            ThreadWatchRun(
                id=ids["thread_watch_run"],
                watch_id=watch.id,
                document_id=ftc_page.document_id,
                results=[{"page_id": ftc_page.id}],
                result_page_ids=[ftc_page.id],
                failure={},
                outcome="candidate_evidence",
                created_at=captured_at,
            ),
            SourceFeed(
                id=ids["source_feed"],
                source_id=source.id,
                connector="federal_register",
                configuration={"fixture": "federal-register-control"},
                enabled=True,
                poll_interval_seconds=3600,
                next_poll_at=captured_at,
                last_polled_at=captured_at,
                last_succeeded_at=captured_at,
                last_error=None,
                created_at=captured_at,
                updated_at=captured_at,
            ),
            SourceScoutWatch(
                id=ids["scout_watch"],
                name="Federal Register control scout",
                connector="federal_register",
                configuration={"fixture": "federal-register-control"},
                fingerprint="a" * 64,
                enabled=True,
                poll_interval_seconds=86400,
                next_poll_at=captured_at,
                last_polled_at=captured_at,
                last_succeeded_at=captured_at,
                last_error=None,
                created_at=captured_at,
                updated_at=captured_at,
            ),
            Job(
                id=ids["job"],
                case_id=case.id,
                source_id=source.id,
                kind="federal_register_poll",
                idempotency_key="federal-register-control-job",
                payload={"case_id": case.id, "source_id": source.id},
                state="succeeded",
                priority=3,
                attempts=1,
                max_attempts=3,
                available_at=captured_at,
                result={"documents_seen": 2},
                completed_at=captured_at,
                created_at=captured_at,
                updated_at=captured_at,
            ),
        )
    )
    session.flush()
    scout_watch = session.get(SourceScoutWatch, ids["scout_watch"])
    content_hash = sha256(finding.content.encode("utf-8")).hexdigest()
    recheck = FindingRecheckProposal(
        id=ids["finding_recheck_proposal"],
        finding_id=finding.id,
        base_content_sha256=content_hash,
        base_updated_at=finding.updated_at,
        proposed_status="verified",
        proposed_assessment=finding.current_assessment,
        rationale="Preserve a legacy Finding-review receipt through M1.",
        authoring_agent="federal-register-control-fixture",
        authoring_model=None,
        created_at=captured_at,
    )
    session.add_all(
        (
            CollectionProposal(
                id=ids["collection_proposal"],
                watch_id=scout_watch.id,
                connector="federal_register",
                fingerprint="b" * 64,
                case_spec={"name": case.name, "slug": case.slug},
                source_spec={"name": source.name},
                feed_spec={"connector": "federal_register"},
                rationale="Accepted legacy Scout receipt for the control Case.",
                discovery_receipt={"documents": 2},
                state="accepted",
                reviewer="federal-register-control-fixture",
                decision_note="Accepted before M1.",
                decided_at=captured_at,
                case_id=case.id,
                created_at=captured_at,
                updated_at=captured_at,
            ),
            recheck,
        )
    )
    session.flush()
    session.add_all(
        (
            FindingRecheckEvidenceRef(
                id="findingrecheckevidence_federal_register_control",
                proposal_id=recheck.id,
                page_id=ftc_page.id,
                role="limiting",
                excerpt="The FTC proposed an order requiring competent and reliable evidence",
                note="Exact legacy Finding-review Page evidence.",
                created_at=captured_at,
            ),
            FindingRecheckDecision(
                id=ids["finding_recheck_decision"],
                proposal_id=recheck.id,
                outcome="rejected",
                reviewer="federal-register-control-fixture",
                decision_note="The original control Finding remains unchanged.",
                applied_content_sha256=None,
                applied_updated_at=None,
                created_at=captured_at,
            ),
        )
    )


def seed_federal_register_control(database, *, base_url="http://testserver", findings_dir: Path | None = None):
    """Seed the checked-in Federal Register control IDs into the isolated test DB."""
    repository = Repository(database, base_url=base_url)
    # This is a checked-in test control rather than a deployment Finding.  The
    # production image intentionally receives Findings through its mounted data
    # volume, while the integration suite must be able to run from the image
    # without relying on mutable host state.
    fixture_path = (
        Path(__file__).parent
        / "fixtures"
        / f"{FEDERAL_REGISTER_FINDING_ID}.md"
    )
    relative_finding_path = Path("cases") / FEDERAL_REGISTER_SLUG / "findings" / fixture_path.name
    finding_path = fixture_path
    if findings_dir is not None:
        finding_path = findings_dir / relative_finding_path
        finding_path.parent.mkdir(parents=True, exist_ok=True)
        finding_path.write_bytes(fixture_path.read_bytes())
    finding_content = finding_path.read_text(encoding="utf-8")
    captured_at = datetime(2026, 7, 18, 12, 39, 56, 748670, tzinfo=timezone.utc)
    with database.session() as session:
        case = Case(
            id=FEDERAL_REGISTER_CASE_ID,
            slug=FEDERAL_REGISTER_SLUG,
            name=FEDERAL_REGISTER_CASE_TITLE,
            purpose=FEDERAL_REGISTER_CASE_PURPOSE,
            research_questions=FEDERAL_REGISTER_RESEARCH_QUESTIONS,
            source_policy=FEDERAL_REGISTER_SOURCE_POLICY,
            created_at=captured_at,
        )
        source = Source(
            id="source_federal_register_control",
            case_id=case.id,
            name="Federal Register API and GovInfo PDFs",
            publisher="Office of the Federal Register, National Archives and Records Administration",
            source_page_url="https://www.federalregister.gov/",
        )
        session.add_all((case, source))
        session.flush()
        definitions = (
            {
                "asset_sha256": FDA_ASSET_SHA256,
                "capture_id": "capture_fda_ai_guidance",
                "document_id": FDA_DOCUMENT_ID,
                "page_id": FDA_PAGE_ID,
                "page_number": 1,
                "title": "Artificial Intelligence-Enabled Device Software Functions: Lifecycle Management and Marketing Submission Recommendations; Draft Guidance for Industry and Food and Drug Administration Staff; Availability",
                "url": "https://www.govinfo.gov/content/pkg/FR-2025-01-07/pdf/2024-31543.pdf",
                "text": "FDA announced draft lifecycle and marketing-submission recommendations for AI-enabled device software functions.",
            },
            {
                "asset_sha256": FTC_ASSET_SHA256,
                "capture_id": "capture_ftc_accessibe",
                "document_id": FTC_DOCUMENT_ID,
                "page_id": FTC_PAGE_ID,
                "page_number": 3,
                "title": "accessiBe; Analysis of Proposed Consent Order To Aid Public Comment",
                "url": "https://www.govinfo.gov/content/pkg/FR-2025-01-06/pdf/2024-31765.pdf",
                "text": "The FTC proposed an order requiring competent and reliable evidence for automated accessibility compliance claims.",
            },
        )
        pages = []
        for definition in definitions:
            asset = Asset(
                sha256=definition["asset_sha256"],
                byte_size=100,
                media_type="application/pdf",
                storage_path=(
                    f"sha256/{definition['asset_sha256'][:2]}/{definition['asset_sha256'][2:4]}/"
                    f"{definition['asset_sha256']}.pdf"
                ),
            )
            capture = Capture(
                id=definition["capture_id"],
                case_id=case.id,
                source_id=source.id,
                url=definition["url"],
                collector="federal-register-control-fixture",
                outcome="succeeded",
                completed_at=captured_at,
            )
            session.add_all((asset, capture))
            session.flush()
            document = Document(
                id=definition["document_id"],
                case_id=case.id,
                source_id=source.id,
                capture_id=capture.id,
                asset_sha256=asset.sha256,
                title=definition["title"],
                status="processed",
                page_count=definition["page_number"],
            )
            session.add(document)
            session.flush()
            page = Page(
                id=definition["page_id"],
                document_id=document.id,
                page_number=definition["page_number"],
                source_label=str(definition["page_number"]),
                text=definition["text"],
                native_text=definition["text"],
                search_text_source="native",
                quality_status="native_searchable",
                char_count=len(definition["text"]),
            )
            session.add(page)
            pages.append(page)
        session.flush()
        finding = Finding(
            id=FEDERAL_REGISTER_FINDING_ID,
            case_id=case.id,
            title="Federal agencies opened 2025 with both AI guidance and enforcement",
            question="How were federal agencies addressing AI-related risks in the opening weeks of 2025?",
            status="verified",
            current_assessment=(
                "Federal agencies were addressing AI risk through complementary regulatory modes. "
                "FDA announced draft lifecycle and marketing-submission recommendations for AI-enabled "
                "medical-device software, while the FTC proposed an order aimed at unsupported claims."
            ),
            content=finding_content,
            path=relative_finding_path.as_posix(),
            citations=[
                {"page_id": FDA_PAGE_ID, "supports": "FDA guidance."},
                {"page_id": FTC_PAGE_ID, "supports": "FTC enforcement."},
            ],
            counterevidence=[],
            coverage_limitations="Fixture scope is limited to two preserved Federal Register pages.",
            authoring_agent="Codex",
            authoring_model="GPT-5",
            created_at=captured_at,
            updated_at=captured_at,
        )
        session.add(finding)
        session.flush()
        _seed_federal_register_legacy_receipts(
            session,
            case=case,
            source=source,
            pages=pages,
            finding=finding,
            captured_at=captured_at,
        )
        session.flush()
    return SimpleNamespace(
        database=database,
        repository=repository,
        service=InvestigationService(database, repository),
        case_id=FEDERAL_REGISTER_CASE_ID,
        finding_id=FEDERAL_REGISTER_FINDING_ID,
        finding_path=finding_path,
        finding_content=finding_content,
        pages=pages,
    )
