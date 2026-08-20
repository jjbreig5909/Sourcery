"""Bounded, read-only deployment verifier for the M1 Investigation Spine.

The default target is the canonical Federal Register control Case. Its checks
read existing PostgreSQL projections and, when configured, the canonical
Finding file; they never create or alter Case, Thread, Finding, evidence, or
legacy-work records. The automated integration test owns the full M1 write
lifecycle. A deliberately narrow write receipt remains available only with an
explicit opt-in and an isolated, disposable Case.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from sqlalchemy import select

from sourcery.config import get_settings
from sourcery.database import Database
from sourcery.investigations import InvestigationService
from sourcery.jobs import JobQueue
from sourcery.models import (
    CollectionProposal,
    Corkboard,
    CorkboardEdge,
    Document,
    EdgeRevisionDecision,
    EdgeRevisionProposal,
    Finding,
    FindingRecheckDecision,
    FindingRecheckProposal,
    Job,
    ProcessingRun,
    Source,
    SourceFeed,
    ThreadPull,
    ThreadWatch,
    ThreadWatchRun,
)
from sourcery.repository import Repository


CONTROL_CASE_ID = "case_1417c35c-b346-4ecc-96f5-7ab7b9aa8c0c"
CONTROL_SLUG = "federal-register-opening-2025"
CONTROL_TITLE = "Federal Register — Opening 2025"
CONTROL_PURPOSE = (
    "Build a restart-safe primary-source corpus of the first 1,000 Federal Register documents "
    "published in 2025."
)
CONTROL_RESEARCH_QUESTIONS = [
    "Which agencies and regulatory topics dominated the opening weeks of 2025?",
    "What rules, proposed rules, and notices reveal policy changes already underway at the start of the year?",
]
CONTROL_SOURCE_POLICY = {
    "approved_hosts": ["www.federalregister.gov", "www.govinfo.gov"]
}
CONTROL_FINDING_ID = "finding_d8dc414f-b7e8-4855-8fc8-bfdd3d7b71e1"
CONTROL_FINDING_PATH = (
    "cases/federal-register-opening-2025/findings/"
    "finding_d8dc414f-b7e8-4855-8fc8-bfdd3d7b71e1.md"
)
CONTROL_FINDING_SHA256 = "ea0fbdbfaa722b3d08554abfb3873919a12a69ed3e125a4f33d0dd73a325148a"
CONTROL_FINDING_CITATIONS = [
    {"page_id": "page_b38c3f94-5b00-44ea-afd0-a13cf44fe7e8", "supports": "FDA guidance."},
    {"page_id": "page_40931573-c46a-4b5c-b35a-89d039b574c3", "supports": "FTC enforcement."},
]
CONTROL_PAGES = (
    {
        "id": "page_b38c3f94-5b00-44ea-afd0-a13cf44fe7e8",
        "document_id": "doc_fba92193-c348-4a9c-bcf3-160afb28547a",
        "source_label": "1",
        "source_url": "https://www.govinfo.gov/content/pkg/FR-2025-01-07/pdf/2024-31543.pdf",
        "asset_sha256": "10d9160931ca95185fe9de1f4897e531f63fd56b7f3c2773ca2b646089573464",
    },
    {
        "id": "page_40931573-c46a-4b5c-b35a-89d039b574c3",
        "document_id": "doc_080a5282-d8c2-4a93-966a-90d3b23e77fd",
        "source_label": "3",
        "source_url": "https://www.govinfo.gov/content/pkg/FR-2025-01-06/pdf/2024-31765.pdf",
        "asset_sha256": "f33e2668f00a3b2e3ed3b83cfe7bf77873c96859264b7954bd8ad3da9180e647",
    },
)
CONTROL_SEARCHES = (
    (
        "FDA lifecycle guidance",
        "lifecycle and marketing-submission recommendations",
        CONTROL_PAGES[0]["id"],
    ),
    (
        "FTC automated-compliance evidence",
        "competent and reliable evidence for automated accessibility compliance claims",
        CONTROL_PAGES[1]["id"],
    ),
)
CONTROL_M1_THREAD = {
    "title": "Opening-week federal AI risk responses",
    "inquiry": "How were federal agencies addressing AI-related risks in the opening weeks of 2025?",
}
MAX_THREADS = 200
DISPOSABLE_SLUG_PREFIXES = ("m1-disposable-", "m1-verification-")


def _arguments(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only verification receipt for Sourcery M1 Investigation Spine",
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--case-id", help="Existing Case ID to inspect without mutation")
    target.add_argument(
        "--case-slug",
        default=CONTROL_SLUG,
        help=f"Existing Case slug to inspect without mutation (default: {CONTROL_SLUG})",
    )
    parser.add_argument(
        "--allow-disposable-writes",
        action="store_true",
        help=(
            "Explicitly allow a narrow write receipt only in a separately named "
            "m1-disposable-* or m1-verification-* --verification-case-id."
        ),
    )
    parser.add_argument(
        "--verification-case-id",
        help="Explicit isolated/disposable Case ID for the opt-in write receipt",
    )
    return parser.parse_args(argv)


def _check(name: str, status: str, detail: str, **values) -> dict:
    if status not in {"passed", "failed", "unverified"}:
        raise ValueError(f"Unsupported verification status: {status}")
    payload = {"name": name, "status": status, "detail": " ".join(detail.split())[:800]}
    if values:
        payload["values"] = values
    return payload


def _resolve_case(service, *, case_id: str | None, case_slug: str | None) -> dict:
    case = service.get_case(case_id) if case_id else service.get_case_by_slug(case_slug)
    if case is None:
        raise AssertionError(f"Unknown Case: {case_id or case_slug}")
    return case


def _is_control_case(case: dict) -> bool:
    return case.get("id") == CONTROL_CASE_ID or case.get("slug") == CONTROL_SLUG


def _summary(checks: list[dict]) -> dict:
    return {
        status: sum(check["status"] == status for check in checks)
        for status in ("passed", "failed", "unverified")
    }


def _repository_for(service, repository):
    return repository or getattr(service, "repository", None)


def _database_for(service):
    return getattr(service, "database", None)


def _safe_relative_finding_path(findings_dir: Path, relative_path: str) -> Path | None:
    try:
        root = findings_dir.resolve()
        candidate = (root / relative_path).resolve()
        return candidate if candidate.is_relative_to(root) else None
    except (OSError, TypeError, ValueError):
        return None


def _control_case_checks(case: dict) -> list[dict]:
    expected = {
        "id": CONTROL_CASE_ID,
        "slug": CONTROL_SLUG,
        "title": CONTROL_TITLE,
        "purpose": CONTROL_PURPOSE,
        "research_questions": CONTROL_RESEARCH_QUESTIONS,
        "source_policy": CONTROL_SOURCE_POLICY,
    }
    checks = []
    for key, wanted in expected.items():
        if key not in case:
            checks.append(_check(f"control_case_{key}", "unverified", f"Case projection did not include {key}."))
        elif case[key] == wanted:
            checks.append(_check(f"control_case_{key}", "passed", f"Control Case {key} matches the fixed invariant."))
        else:
            checks.append(
                _check(
                    f"control_case_{key}",
                    "failed",
                    f"Control Case {key} differs from the accepted invariant.",
                    expected=wanted,
                    actual=case[key],
                )
            )
    return checks


def _control_page_checks(repository) -> list[dict]:
    if repository is None:
        return [
            _check(
                f"control_page_{expectation['id']}",
                "unverified",
                "Repository read projection is unavailable to this verifier invocation.",
            )
            for expectation in CONTROL_PAGES
        ]
    checks = []
    for expectation in CONTROL_PAGES:
        try:
            page = repository.get_page(expectation["id"])
            asset = repository.get_asset(expectation["asset_sha256"])
        except Exception as error:
            checks.append(
                _check(
                    f"control_page_{expectation['id']}",
                    "failed",
                    f"The fixed Page could not be read ({type(error).__name__}).",
                )
            )
            continue
        if page is None:
            checks.append(
                _check(f"control_page_{expectation['id']}", "failed", "The fixed control Page is missing.")
            )
            continue
        page_expected = {
            "id": expectation["id"],
            "document_id": expectation["document_id"],
            "source_label": expectation["source_label"],
            "source_url": expectation["source_url"],
            "asset_sha256": expectation["asset_sha256"],
        }
        mismatches = {
            key: {"expected": value, "actual": page.get(key)}
            for key, value in page_expected.items()
            if page.get(key) != value
        }
        expected_lightbox = f"{repository.base_url}/lightbox/pages/{expectation['id']}"
        if page.get("lightbox_url") != expected_lightbox:
            mismatches["lightbox_url"] = {
                "expected": expected_lightbox,
                "actual": page.get("lightbox_url"),
            }
        if asset is None or asset.get("sha256") != expectation["asset_sha256"]:
            mismatches["asset"] = {"expected": expectation["asset_sha256"], "actual": asset}
        checks.append(
            _check(
                f"control_page_{expectation['id']}",
                "failed" if mismatches else "passed",
                "Fixed Page, Document, source label/URL, Asset, and Lightbox projection match."
                if not mismatches
                else "One or more fixed Page invariants differ.",
                mismatches=mismatches or None,
            )
        )
    return checks


def _control_search_checks(repository, case_id: str) -> list[dict]:
    if repository is None:
        return [
            _check(
                f"control_search_{label}",
                "unverified",
                "Repository exact-search projection is unavailable to this verifier invocation.",
            )
            for label, _phrase, _page_id in CONTROL_SEARCHES
        ]
    checks = []
    for label, phrase, page_id in CONTROL_SEARCHES:
        try:
            results = repository.search_exact(case_id=case_id, phrase=phrase, limit=5)
        except Exception as error:
            checks.append(
                _check(
                    f"control_search_{label}",
                    "failed",
                    f"Bounded exact search could not complete ({type(error).__name__}).",
                )
            )
            continue
        result_page_ids = [result.get("page_id") for result in results]
        valid = page_id in result_page_ids and len(results) <= 5
        checks.append(
            _check(
                f"control_search_{label}",
                "passed" if valid else "failed",
                "The bounded exact search retains the fixed control Page."
                if valid
                else "The bounded exact search no longer returns the fixed control Page.",
                phrase=phrase,
                expected_page_id=page_id,
                actual_page_ids=result_page_ids,
            )
        )
    return checks


def _read_finding_cache(service) -> dict | None:
    database = _database_for(service)
    if database is None:
        return None
    with database.session() as session:
        finding = session.get(Finding, CONTROL_FINDING_ID)
        if finding is None:
            return None
        return {
            "id": finding.id,
            "case_id": finding.case_id,
            "status": finding.status,
            "citations": finding.citations,
            "path": finding.path,
            "content": finding.content,
            "updated_at": finding.updated_at,
        }


def _control_finding_checks(service, *, findings_dir: Path | None) -> list[dict]:
    try:
        finding = _read_finding_cache(service)
    except Exception as error:
        return [
            _check(
                "control_finding_cache",
                "failed",
                f"The control Finding cache could not be read ({type(error).__name__}).",
            )
        ]
    if finding is None:
        return [_check("control_finding_cache", "unverified", "Finding cache is unavailable to this invocation.")]

    expected = {
        "id": CONTROL_FINDING_ID,
        "case_id": CONTROL_CASE_ID,
        "status": "verified",
        "citations": CONTROL_FINDING_CITATIONS,
        "path": CONTROL_FINDING_PATH,
    }
    mismatches = {
        key: {"expected": value, "actual": finding[key]}
        for key, value in expected.items()
        if finding[key] != value
    }
    cache_sha256 = sha256(finding["content"].encode("utf-8")).hexdigest()
    if cache_sha256 != CONTROL_FINDING_SHA256:
        mismatches["cache_content_sha256"] = {
            "expected": CONTROL_FINDING_SHA256,
            "actual": cache_sha256,
        }
    checks = [
        _check(
            "control_finding_cache",
            "failed" if mismatches else "passed",
            "Fixed Finding ID, legacy status, citations, path, and cache content match."
            if not mismatches
            else "One or more fixed Finding cache invariants differ.",
            mismatches=mismatches or None,
            cache_content_sha256=cache_sha256,
        )
    ]
    if findings_dir is None:
        checks.append(
            _check(
                "control_finding_file",
                "unverified",
                "No Findings root was supplied, so the canonical file was not opened.",
            )
        )
        return checks

    file_path = _safe_relative_finding_path(findings_dir, finding["path"])
    if file_path is None:
        checks.append(
            _check("control_finding_file", "failed", "The cached Finding path escapes the configured Findings root.")
        )
        return checks
    if not file_path.is_file():
        checks.append(
            _check(
                "control_finding_file",
                "unverified",
                "The configured Findings root does not contain the control Finding file.",
                path=str(file_path),
            )
        )
        return checks
    try:
        file_bytes = file_path.read_bytes()
    except OSError as error:
        checks.append(
            _check(
                "control_finding_file",
                "unverified",
                f"The control Finding file could not be read safely ({type(error).__name__}).",
            )
        )
        return checks
    file_sha256 = sha256(file_bytes).hexdigest()
    file_mismatches = {}
    if file_sha256 != CONTROL_FINDING_SHA256:
        file_mismatches["canonical_file_sha256"] = {
            "expected": CONTROL_FINDING_SHA256,
            "actual": file_sha256,
        }
    if file_bytes.decode("utf-8", errors="replace") != finding["content"]:
        file_mismatches["file_cache_content"] = "Canonical file differs from the cached Finding content."
    checks.append(
        _check(
            "control_finding_file",
            "failed" if file_mismatches else "passed",
            "Canonical Finding file bytes and cache content match the accepted SHA-256 invariant."
            if not file_mismatches
            else "Canonical Finding file or cache content differs from the accepted invariant.",
            path=str(file_path),
            file_sha256=file_sha256,
            mismatches=file_mismatches or None,
        )
    )
    return checks


def _coverage_check(brief: dict) -> dict:
    coverage = brief.get("coverage") if isinstance(brief, dict) else None
    if not isinstance(coverage, dict):
        return _check("control_coverage", "failed", "Case Brief did not return a coverage projection.")
    try:
        known_pages = int(coverage["known_pages"])
        searchable_pages = int(coverage["searchable_pages"])
    except (KeyError, TypeError, ValueError):
        return _check("control_coverage", "failed", "Coverage lacks numeric known/searchable Page fields.")
    absence = coverage.get("absence_qualification")
    valid = known_pages >= searchable_pages >= 0 and isinstance(absence, str) and bool(absence.strip())
    return _check(
        "control_coverage",
        "passed" if valid else "failed",
        "Coverage and the absence qualification are present without assuming a fixed live count."
        if valid
        else "Coverage is missing a valid absence qualification or has impossible page counts.",
        known_pages=known_pages,
        searchable_pages=searchable_pages,
    )


def _m1_flow_check(service, *, threads: list[dict]) -> list[dict]:
    matching = [
        thread
        for thread in threads
        if thread.get("title") == CONTROL_M1_THREAD["title"]
        and thread.get("inquiry") == CONTROL_M1_THREAD["inquiry"]
    ]
    if not matching:
        return [
            _check(
                "control_m1_flow",
                "unverified",
                "No explicit Federal Register M1 flow Thread is present; an unbackfilled Case may validly be empty.",
            )
        ]
    if len(matching) != 1:
        return [
            _check(
                "control_m1_flow",
                "failed",
                "More than one Thread claims the fixed Federal Register M1 flow identity.",
                count=len(matching),
            )
        ]
    thread = matching[0]
    try:
        detail = service.get_thread(thread["id"])
        lineage = service.get_finding_contributions(CONTROL_FINDING_ID, include_withdrawn=True)
    except Exception as error:
        return [
            _check(
                "control_m1_flow",
                "failed",
                f"The explicit M1 flow could not be inspected ({type(error).__name__}).",
            )
        ]
    reads = detail.get("current_reads", [])
    resolutions = detail.get("resolutions", [])
    referenced_pages = {
        reference.get("page_id")
        for read in reads
        for reference in read.get("references", [])
        if reference.get("target_type") == "page"
    }
    resolution_ids = {resolution.get("id") for resolution in resolutions}
    has_contribution = any(
        contribution.get("thread_id") == thread["id"]
        and contribution.get("resolution_id") in resolution_ids
        for contribution in lineage.get("contributions", [])
    )
    expected_pages = {page["id"] for page in CONTROL_PAGES}
    valid = (
        detail.get("state") == "resolved"
        and bool(reads)
        and bool(resolutions)
        and expected_pages.issubset(referenced_pages)
        and has_contribution
    )
    return [
        _check(
            "control_m1_flow",
            "passed" if valid else "failed",
            "The explicit Thread, immutable Current Reads, Resolution history, and Finding contribution are inspectable."
            if valid
            else "The explicit M1 flow is incomplete or no longer inspectable.",
            thread_id=thread["id"],
            state=detail.get("state"),
            current_read_count=len(reads),
            resolution_count=len(resolutions),
            referenced_page_ids=sorted(referenced_pages),
            contribution_present=has_contribution,
        )
    ]


def _legacy_conversion_and_receipt_checks(service, *, case: dict, threads: list[dict]) -> list[dict]:
    database = _database_for(service)
    if database is None:
        return [
            _check(
                "legacy_conversion_signatures",
                "unverified",
                "Direct legacy-record inspection is unavailable to this verifier invocation.",
            ),
            _check("legacy_receipts", "unverified", "Direct legacy-record inspection is unavailable to this verifier invocation."),
        ]
    try:
        with database.session() as session:
            pulls = session.scalars(
                select(ThreadPull)
                .join(CorkboardEdge, CorkboardEdge.id == ThreadPull.edge_id)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(Corkboard.case_id == case["id"])
                .order_by(ThreadPull.created_at, ThreadPull.id)
                .limit(MAX_THREADS)
            ).all()
            watches = session.scalars(
                select(ThreadWatch)
                .join(CorkboardEdge, CorkboardEdge.id == ThreadWatch.edge_id)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(Corkboard.case_id == case["id"])
                .order_by(ThreadWatch.created_at, ThreadWatch.id)
                .limit(MAX_THREADS)
            ).all()
            edges = session.scalars(
                select(CorkboardEdge)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(Corkboard.case_id == case["id"])
                .order_by(CorkboardEdge.created_at, CorkboardEdge.id)
                .limit(MAX_THREADS)
            ).all()
            jobs = session.scalars(
                select(Job).where(Job.case_id == case["id"]).order_by(Job.created_at, Job.id).limit(MAX_THREADS)
            ).all()
            findings = session.scalars(
                select(Finding).where(Finding.case_id == case["id"]).order_by(Finding.created_at, Finding.id).limit(MAX_THREADS)
            ).all()
            proposals = session.scalars(
                select(CollectionProposal)
                .where(CollectionProposal.case_id == case["id"])
                .order_by(CollectionProposal.created_at, CollectionProposal.id)
                .limit(MAX_THREADS)
            ).all()
            legacy_ids = {record.id for record in [*pulls, *watches, *edges, *jobs, *findings, *proposals]}
            thread_ids = {thread.get("id") for thread in threads}
            id_collisions = sorted(thread_ids & legacy_ids)
            research_questions = case.get("research_questions")
            if not isinstance(research_questions, list):
                research_questions = []
            legacy_text = {
                value
                for value in [
                    *research_questions,
                    *(pull.question for pull in pulls),
                    *(watch.description for watch in watches),
                    *(edge.relationship for edge in edges),
                ]
                if isinstance(value, str) and value.strip()
            }
            text_matches = [
                {"thread_id": thread["id"], "field": field}
                for thread in threads
                if (thread.get("title"), thread.get("inquiry"))
                != (CONTROL_M1_THREAD["title"], CONTROL_M1_THREAD["inquiry"])
                for field in ("title", "inquiry")
                if thread.get(field) in legacy_text
            ]
            receipt_samples = {
                "job": jobs[0] if jobs else None,
                "pull": pulls[0] if pulls else None,
                "watch": watches[0] if watches else None,
                "watch_run": session.scalar(
                    select(ThreadWatchRun)
                    .join(ThreadWatch, ThreadWatch.id == ThreadWatchRun.watch_id)
                    .join(CorkboardEdge, CorkboardEdge.id == ThreadWatch.edge_id)
                    .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                    .where(Corkboard.case_id == case["id"])
                    .order_by(ThreadWatchRun.created_at, ThreadWatchRun.id)
                    .limit(1)
                ),
                "feed": session.scalar(
                    select(SourceFeed)
                    .join(Source, Source.id == SourceFeed.source_id)
                    .where(Source.case_id == case["id"])
                    .order_by(SourceFeed.created_at, SourceFeed.id)
                    .limit(1)
                ),
                "scout": proposals[0] if proposals else None,
                "corkboard": session.scalar(
                    select(Corkboard).where(Corkboard.case_id == case["id"]).order_by(Corkboard.created_at, Corkboard.id).limit(1)
                ),
                "edge_review": session.scalar(
                    select(EdgeRevisionDecision)
                    .join(EdgeRevisionProposal, EdgeRevisionProposal.id == EdgeRevisionDecision.proposal_id)
                    .join(CorkboardEdge, CorkboardEdge.id == EdgeRevisionProposal.edge_id)
                    .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                    .where(Corkboard.case_id == case["id"])
                    .order_by(EdgeRevisionDecision.created_at, EdgeRevisionDecision.id)
                    .limit(1)
                ),
                "finding_review": session.scalar(
                    select(FindingRecheckDecision)
                    .join(FindingRecheckProposal, FindingRecheckProposal.id == FindingRecheckDecision.proposal_id)
                    .join(Finding, Finding.id == FindingRecheckProposal.finding_id)
                    .where(Finding.case_id == case["id"])
                    .order_by(FindingRecheckDecision.created_at, FindingRecheckDecision.id)
                    .limit(1)
                ),
                "processing": session.scalar(
                    select(ProcessingRun)
                    .join(Document, Document.id == ProcessingRun.document_id)
                    .where(Document.case_id == case["id"])
                    .order_by(ProcessingRun.started_at, ProcessingRun.id)
                    .limit(1)
                ),
            }
    except Exception as error:
        return [
            _check(
                "legacy_conversion_signatures",
                "failed",
                f"Legacy-record inspection could not complete ({type(error).__name__}).",
            )
        ]

    conversion_status = "failed" if id_collisions else ("unverified" if text_matches else "passed")
    conversion_detail = (
        "A first-class Thread ID collides with a legacy record identity."
        if id_collisions
        else "Potential legacy wording overlap requires human provenance review."
        if text_matches
        else "No first-class Thread shows an identifier or wording conversion signature from legacy records."
    )
    checks = [
        _check(
            "legacy_conversion_signatures",
            conversion_status,
            conversion_detail,
            legacy_id_collisions=id_collisions,
            legacy_text_matches=text_matches,
            inspected_thread_count=len(threads),
        )
    ]
    for label, record in receipt_samples.items():
        if record is None:
            checks.append(
                _check(
                    f"legacy_receipt_{label}",
                    "unverified",
                    "No representative legacy receipt is present; absence is not treated as a regression.",
                )
            )
            continue
        values = {"id": record.id}
        for field in ("state", "outcome", "status", "enabled", "updated_at", "completed_at"):
            if hasattr(record, field):
                value = getattr(record, field)
                output_field = f"legacy_{field}" if field == "status" else field
                values[output_field] = value.isoformat() if hasattr(value, "isoformat") else value
        checks.append(
            _check(
                f"legacy_receipt_{label}",
                "passed",
                "A bounded representative legacy receipt remains inspectable without mutation.",
                **values,
            )
        )
    return checks


def _read_only_receipt(service, case: dict, *, repository=None, findings_dir: Path | None = None) -> dict:
    """Build a bounded projection using read-only service/repository calls only."""
    repository = _repository_for(service, repository)
    brief = service.get_case_brief(case["id"])
    threads = service.list_threads(case["id"], limit=MAX_THREADS)
    state_counts = {state: 0 for state in ("active", "waiting", "resolved", "dead")}
    current_read_count = 0
    resolution_count = 0
    for thread in threads:
        state_counts[thread["state"]] = state_counts.get(thread["state"], 0) + 1
        current_read_count += int(thread.get("current_read") is not None)
        resolution_count += int(thread.get("current_resolution") is not None)

    checks = [
        _check("case_read", "passed", "Existing Case, Brief, and bounded Thread projection were read without mutation.")
    ]
    if _is_control_case(case):
        checks.extend(_control_case_checks(case))
        checks.extend(_control_page_checks(repository))
        checks.extend(_control_search_checks(repository, case["id"]))
        checks.extend(_control_finding_checks(service, findings_dir=findings_dir))
        checks.append(_coverage_check(brief))
        checks.extend(_m1_flow_check(service, threads=threads))
        checks.extend(_legacy_conversion_and_receipt_checks(service, case=case, threads=threads))
    else:
        checks.append(
            _check(
                "control_invariants",
                "unverified",
                "The explicit target is not the canonical Federal Register control Case.",
            )
        )

    summary = _summary(checks)
    return {
        "mode": "read_only",
        "passed": summary["failed"] == 0,
        "status": "passed" if summary["failed"] == 0 else "failed",
        "case": {"id": case["id"], "slug": case["slug"], "title": case["title"]},
        "checks": checks,
        "summary": summary,
        "threads": {
            "inspected": len(threads),
            "state_counts": state_counts,
            "threads_with_current_reads": current_read_count,
            "currently_resolved": resolution_count,
        },
        "brief": {
            "current_picture_count": len(brief["current_picture"]),
            "most_active_count": len(brief["most_active_threads"]),
            "needs_you_count": len(brief["needs_you"]),
            "important_findings_count": len(brief["important_findings"]),
            "known_pages": brief["coverage"].get("known_pages"),
            "searchable_pages": brief["coverage"].get("searchable_pages"),
        },
        "safety": {
            "mutated": False,
            "network_acquisition": False,
            "semantic_backfill": False,
            "default_target": CONTROL_SLUG,
        },
    }


def _disposable_write_receipt(service, *, target_case_id: str, inspected_case: dict) -> dict:
    """Perform only a narrow, attributable write in an explicit disposable Case."""
    target = _resolve_case(service, case_id=target_case_id, case_slug=None)
    if target["id"] == inspected_case["id"] or target["slug"] == CONTROL_SLUG:
        raise AssertionError("Refusing to mutate the canonical Federal Register control Case")
    if not target["slug"].startswith(DISPOSABLE_SLUG_PREFIXES):
        raise AssertionError(
            "Refusing to mutate a non-disposable verification Case; use an "
            "m1-disposable-* or m1-verification-* Case"
        )

    marker = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    section = service.create_section(
        case_id=target["id"],
        title=f"Disposable M1 verifier receipt {marker}",
    )
    thread = service.create_thread(
        case_id=target["id"],
        title=f"Disposable verifier thread {marker}",
        inquiry="Confirm that the isolated M1 verification Case accepts a new Thread receipt.",
        actor="verify-m1-investigation-spine",
        section_id=section["id"],
    )
    return {
        "mode": "disposable_write_check",
        "passed": True,
        "target_case": {"id": target["id"], "slug": target["slug"], "title": target["title"]},
        "created": {
            "section_id": section["id"],
            "thread_id": thread["thread"]["id"],
            "initial_state_change_id": thread["state_change"]["id"],
        },
        "safety": {
            "isolated_case_required": True,
            "control_case_rejected": True,
            "complete_write_lifecycle": "covered by automated integration tests, not this verifier",
        },
    }


def verify(
    *,
    service,
    case_id: str | None = None,
    case_slug: str | None = CONTROL_SLUG,
    allow_disposable_writes: bool = False,
    verification_case_id: str | None = None,
    repository=None,
    findings_dir: Path | str | None = None,
) -> dict:
    """Verify an existing M1 Case without mutation unless explicitly opted in."""
    if allow_disposable_writes and not verification_case_id:
        raise AssertionError("--allow-disposable-writes requires --verification-case-id")
    if verification_case_id and not allow_disposable_writes:
        raise AssertionError("--verification-case-id requires --allow-disposable-writes")

    inspected_case = _resolve_case(service, case_id=case_id, case_slug=case_slug)
    if not allow_disposable_writes:
        root = Path(findings_dir) if findings_dir is not None else None
        return _read_only_receipt(service, inspected_case, repository=repository, findings_dir=root)
    return _disposable_write_receipt(
        service,
        target_case_id=verification_case_id,
        inspected_case=inspected_case,
    )


def main(argv=None, *, service=None) -> int:
    try:
        args = _arguments(argv)
        findings_dir = None
        if service is None:
            settings = get_settings()
            database = Database(settings.database_url)
            repository = Repository(database, base_url=settings.base_url)
            service = InvestigationService(database, repository, operations=JobQueue(database))
            findings_dir = settings.findings_dir
        receipt = verify(
            service=service,
            case_id=args.case_id,
            case_slug=None if args.case_id else args.case_slug,
            allow_disposable_writes=args.allow_disposable_writes,
            verification_case_id=args.verification_case_id,
            findings_dir=findings_dir,
        )
        exit_code = 0 if receipt.get("passed") else 1
    except AssertionError as error:
        receipt = {"passed": False, "status": "failed", "error": str(error)[:1000]}
        exit_code = 1
    except Exception as error:
        receipt = {
            "passed": False,
            "status": "failed",
            "error": f"Verification could not complete safely ({type(error).__name__})",
        }
        exit_code = 1
    print(json.dumps(receipt, ensure_ascii=False, separators=(",", ":"), default=str))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
