import argparse
import json
import sys
from datetime import date
from pathlib import Path

from sourcery.config import get_settings
from sourcery.database import Database
from sourcery.extract import PdfExtractor
from sourcery.feeds import configure_feed
from sourcery.findings import FindingService
from sourcery.intake import IntakeService
from sourcery.jobs import JobQueue
from sourcery.librarian import Librarian
from sourcery.manifests import load_manifest
from sourcery.ocr import OcrProfile
from sourcery.repository import Repository
from sourcery.worker import build_worker
from sourcery.scout import CollectionScoutService


def ingest_manifest(path, *, repository, intake, extractor):
    manifest = load_manifest(path)
    case = repository.create_case(**manifest["case"])
    source = repository.create_source(case_id=case["id"], **manifest["source"])
    ingested = 0
    reused = 0
    documents = []
    for index, item in enumerate(manifest["documents"], start=1):
        existing = repository.find_document_by_url(case["id"], item["url"])
        if existing:
            document_id = existing["id"]
            reused += 1
            if existing["status"] != "processed":
                extractor.extract_document(document_id)
        else:
            print(f"[{index}/{len(manifest['documents'])}] Acquiring {item['title']}", file=sys.stderr, flush=True)
            acquired = intake.ingest_url(
                case_id=case["id"],
                source_id=source["id"],
                url=item["url"],
                title=item["title"],
                source_date=date.fromisoformat(item["source_date"]) if item.get("source_date") else None,
                referrer=source["source_page_url"],
            )
            document_id = acquired.document_id
            extractor.extract_document(document_id)
            ingested += 1
        documents.append(document_id)
    return {
        "case_id": case["id"],
        "case_slug": case["slug"],
        "source_id": source["id"],
        "ingested_documents": ingested,
        "reused_documents": reused,
        "document_ids": documents,
        "coverage": repository.get_case_coverage(case["id"]),
    }


def _services():
    settings = get_settings()
    database = Database(settings.database_url)
    repository = Repository(database, base_url=settings.base_url)
    return (
        settings,
        repository,
        IntakeService(repository, raw_dir=settings.raw_dir, max_download_bytes=settings.max_download_bytes),
        PdfExtractor(repository, raw_dir=settings.raw_dir),
        FindingService(repository, findings_dir=settings.findings_dir),
    )


def _parser():
    parser = argparse.ArgumentParser(prog="sourcery")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest-manifest", help="Acquire and extract an approved Case manifest")
    ingest.add_argument("path", type=Path)
    feed = commands.add_parser("configure-feed", help="Configure one checked-in approved source feed")
    feed.add_argument("path", type=Path)
    scout = commands.add_parser("configure-scout-watch", help="Configure one metadata-only source Scout watch")
    scout.add_argument("path", type=Path)
    decision = commands.add_parser("decide-collection-proposal", help="Explicitly accept or reject one Scout proposal")
    decision.add_argument("proposal_id")
    decision.add_argument("--outcome", required=True, choices=("accepted", "rejected"))
    decision.add_argument("--reviewer", required=True)
    decision.add_argument("--note", required=True)
    worker = commands.add_parser("worker", help="Run the durable Docarr/Papermill worker")
    worker.add_argument("--once", action="store_true", help="Process at most one ready job")
    search = commands.add_parser("search", help="Search one Case")
    search.add_argument("case_id")
    search.add_argument("query")
    search.add_argument("--exact", action="store_true")
    search.add_argument("--limit", type=int, default=20)
    coverage = commands.add_parser("coverage", help="Report one Case's processing coverage")
    coverage.add_argument("case_id")
    pulse = commands.add_parser("pulse", help="Report one Case's feed, job, failure, and coverage status")
    pulse.add_argument("case_id")
    reclassify = commands.add_parser(
        "reclassify-case",
        help="Reclassify original PDF pages without changing evidence IDs",
    )
    reclassify.add_argument("case_id")
    reclassify.add_argument("--enqueue-ocr", action="store_true")
    reprocess = commands.add_parser("request-reprocessing", help="Request controlled OCR reprocessing for one Page")
    reprocess.add_argument("page_id")
    reprocess.add_argument("--reason", required=True)
    reprocess.add_argument("--force", action="store_true")
    finding = commands.add_parser("create-finding", help="Create a Finding from a JSON payload")
    finding.add_argument("payload", type=Path)
    commands.add_parser("stats", help="Report corpus totals")
    return parser


def main():
    args = _parser().parse_args()
    _settings, repository, intake, extractor, finding_service = _services()
    if args.command == "ingest-manifest":
        result = ingest_manifest(args.path, repository=repository, intake=intake, extractor=extractor)
    elif args.command == "configure-feed":
        result = configure_feed(args.path, repository=repository, queue=JobQueue(repository.database))
    elif args.command == "configure-scout-watch":
        result = CollectionScoutService(repository.database, repository).configure_watch(args.path)
    elif args.command == "decide-collection-proposal":
        result = CollectionScoutService(repository.database, repository).decide_proposal(
            proposal_id=args.proposal_id, outcome=args.outcome, reviewer=args.reviewer, decision_note=args.note,
        )
    elif args.command == "worker":
        worker = build_worker(_settings)
        if not args.once:
            worker.run_forever()
            return
        result = worker.run_once()
    elif args.command == "search":
        if args.exact:
            result = repository.search_exact(case_id=args.case_id, phrase=args.query, limit=args.limit)
        else:
            result = repository.search(case_id=args.case_id, query=args.query, limit=args.limit)
    elif args.command == "coverage":
        result = repository.get_case_coverage(args.case_id)
    elif args.command == "pulse":
        result = JobQueue(repository.database).get_case_pulse(args.case_id)
    elif args.command == "reclassify-case":
        result = extractor.reclassify_case(args.case_id, enqueue_ocr=args.enqueue_ocr)
    elif args.command == "request-reprocessing":
        ocr_profile = OcrProfile(
            language=_settings.ocr_language,
            timeout_seconds=_settings.ocr_timeout_seconds,
            render_dpi=_settings.ocr_render_dpi,
            min_confidence=_settings.ocr_min_confidence,
        )
        result = Librarian(
            repository,
            operations=JobQueue(repository.database),
            ocr_profile=ocr_profile,
        ).request_reprocessing(page_id=args.page_id, reason=args.reason, force=args.force)
    elif args.command == "create-finding":
        result = finding_service.create_finding(**json.loads(args.payload.read_text(encoding="utf-8")))
    elif args.command == "stats":
        result = repository.corpus_stats()
    else:
        raise AssertionError(args.command)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
