from datetime import timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from sourcery.edge_review import required_text
from sourcery.ids import new_id
from sourcery.models import (
    Case,
    Corkboard,
    CorkboardEdge,
    Document,
    Finding,
    ThreadWatch,
    ThreadWatchRun,
    utcnow,
)


def _timestamp(value):
    return value.astimezone(timezone.utc).isoformat()


def _watch_dict(watch):
    return {
        "id": watch.id,
        "edge_id": watch.edge_id,
        "description": watch.description,
        "queries": list(watch.queries),
        "result_limit": watch.result_limit,
        "enabled": watch.enabled,
        "created_at": _timestamp(watch.created_at),
        "updated_at": _timestamp(watch.updated_at),
    }


def _run_dict(run):
    return {
        "id": run.id,
        "watch_id": run.watch_id,
        "document_id": run.document_id,
        "results": list(run.results),
        "result_page_ids": list(run.result_page_ids),
        "failure": dict(run.failure),
        "outcome": run.outcome,
        "created_at": _timestamp(run.created_at),
    }


def _queries(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 5:
        raise ValueError("Thread Watch requires between 1 and 5 queries")
    normalized = [required_text(value, "Thread Watch query", 500) for value in values]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Thread Watch queries must be unique")
    return normalized


class ThreadWatchService:
    def __init__(self, database, repository):
        self.database = database
        self.repository = repository

    def watch_edge(self, *, corkboard_id, edge_id, description, queries, result_limit=5):
        description = required_text(description, "Thread Watch description", 2000)
        queries = _queries(queries)
        result_limit = min(max(int(result_limit), 1), 20)
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            edge = session.get(CorkboardEdge, edge_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            if edge is None:
                raise ValueError(f"Unknown edge: {edge_id}")
            if edge.corkboard_id != board.id:
                raise ValueError("Edge does not belong to the Corkboard")
            now = utcnow()
            inserted_id = session.scalar(
                insert(ThreadWatch)
                .values(
                    id=new_id("watch"),
                    edge_id=edge.id,
                    description=description,
                    queries=queries,
                    result_limit=result_limit,
                    enabled=True,
                    created_at=now,
                    updated_at=now,
                )
                .on_conflict_do_nothing(index_elements=[ThreadWatch.edge_id])
                .returning(ThreadWatch.id)
            )
            watch = session.get(ThreadWatch, inserted_id) if inserted_id else session.scalar(
                select(ThreadWatch).where(ThreadWatch.edge_id == edge.id)
            )
            expected = (description, queries, result_limit, True)
            observed = (watch.description, watch.queries, watch.result_limit, watch.enabled)
            if observed != expected:
                raise ValueError("Existing Thread Watch configuration differs; replace it through a reviewed change")
            session.flush()
            return _watch_dict(watch)

    def set_enabled(self, *, corkboard_id, edge_id, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("Thread Watch enabled state must be true or false")
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            edge = session.get(CorkboardEdge, edge_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            if edge is None:
                raise ValueError(f"Unknown edge: {edge_id}")
            if edge.corkboard_id != board.id:
                raise ValueError("Edge does not belong to the Corkboard")
            watch = session.scalar(select(ThreadWatch).where(ThreadWatch.edge_id == edge.id).with_for_update())
            if watch is None:
                raise ValueError(f"Unknown Thread Watch for edge: {edge_id}")
            watch.enabled = enabled
            watch.updated_at = utcnow()
            session.flush()
            return _watch_dict(watch)

    def get_thread_watch(self, corkboard_id, edge_id):
        with self.database.session() as session:
            board = session.get(Corkboard, corkboard_id)
            edge = session.get(CorkboardEdge, edge_id)
            if board is None:
                raise ValueError(f"Unknown Corkboard: {corkboard_id}")
            if edge is None:
                raise ValueError(f"Unknown edge: {edge_id}")
            if edge.corkboard_id != board.id:
                raise ValueError("Edge does not belong to the Corkboard")
            watch = session.scalar(select(ThreadWatch).where(ThreadWatch.edge_id == edge.id))
            if watch is None:
                return None
            runs = session.scalars(
                select(ThreadWatchRun)
                .where(ThreadWatchRun.watch_id == watch.id)
                .order_by(ThreadWatchRun.created_at.desc(), ThreadWatchRun.id.desc())
                .limit(20)
            ).all()
            return {**_watch_dict(watch), "runs": [_run_dict(run) for run in runs]}

    def get_watch_for_edge(self, edge_id):
        with self.database.session() as session:
            watch = session.scalar(select(ThreadWatch).where(ThreadWatch.edge_id == edge_id))
            return _watch_dict(watch) if watch else None

    def has_enabled_watches(self, case_id):
        with self.database.session() as session:
            return session.scalar(
                select(ThreadWatch.id)
                .join(CorkboardEdge, CorkboardEdge.id == ThreadWatch.edge_id)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(Corkboard.case_id == case_id, ThreadWatch.enabled.is_(True))
                .limit(1)
            ) is not None

    def run_watches_for_document(self, *, case_id, document_id):
        with self.database.session() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise KeyError(f"Unknown document: {document_id}")
            if document.case_id != case_id:
                raise ValueError("Document does not belong to the Thread Watch Case")
            watches = session.scalars(
                select(ThreadWatch)
                .join(CorkboardEdge, CorkboardEdge.id == ThreadWatch.edge_id)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(Corkboard.case_id == case_id, ThreadWatch.enabled.is_(True))
                .order_by(ThreadWatch.created_at, ThreadWatch.id)
            ).all()
            snapshots = [_watch_dict(watch) for watch in watches]
        runs = [self._run_watch(watch, case_id=case_id, document_id=document_id) for watch in snapshots]
        return {"document_id": document_id, "watch_runs": runs}

    def _run_watch(self, watch, *, case_id, document_id):
        results = []
        page_ids = set()
        failure = {}
        try:
            for query in watch["queries"]:
                remaining = watch["result_limit"] - len(results)
                if remaining <= 0:
                    break
                for result in self.repository.search_document(
                    case_id=case_id,
                    document_id=document_id,
                    query=query,
                    limit=remaining,
                ):
                    page_id = result["page_id"]
                    if page_id in page_ids:
                        continue
                    page_ids.add(page_id)
                    results.append({
                        "query": query,
                        "passage_id": result["passage_id"],
                        "page_id": page_id,
                        "document_title": result["document_title"],
                        "page_number": result["page_number"],
                        "source_label": result["source_label"],
                        "excerpt": result["text"],
                        "lightbox_url": result["lightbox_url"],
                        "match_reason": result["match_reason"],
                    })
                    if len(results) >= watch["result_limit"]:
                        break
        except Exception as error:
            failure = {
                "error_type": type(error).__name__[:120],
                "message": " ".join(str(error).split())[:500] or "Thread Watch search failed",
            }
        outcome = "failed" if failure else ("candidate_evidence" if results else "no_new_evidence")
        created_at = utcnow()
        with self.database.session() as session:
            inserted_id = session.scalar(
                insert(ThreadWatchRun)
                .values(
                    id=new_id("watchrun"),
                    watch_id=watch["id"],
                    document_id=document_id,
                    results=results,
                    result_page_ids=[item["page_id"] for item in results],
                    failure=failure,
                    outcome=outcome,
                    created_at=created_at,
                )
                .on_conflict_do_nothing(index_elements=[ThreadWatchRun.watch_id, ThreadWatchRun.document_id])
                .returning(ThreadWatchRun.id)
            )
            run = session.get(ThreadWatchRun, inserted_id) if inserted_id else session.scalar(
                select(ThreadWatchRun).where(
                    ThreadWatchRun.watch_id == watch["id"],
                    ThreadWatchRun.document_id == document_id,
                )
            )
            session.flush()
            return {**_run_dict(run), "created": inserted_id is not None}

    def list_findings_needing_recheck(self, case_id, *, limit=20):
        bounded_limit = min(max(int(limit), 1), 20)
        with self.database.session() as session:
            if session.get(Case, case_id) is None:
                raise ValueError(f"Unknown Case: {case_id}")
            findings = session.scalars(
                select(Finding)
                .where(Finding.case_id == case_id)
                .order_by(Finding.updated_at.desc(), Finding.id)
                .limit(bounded_limit)
            ).all()
            candidate_runs = session.scalars(
                select(ThreadWatchRun)
                .join(ThreadWatch, ThreadWatch.id == ThreadWatchRun.watch_id)
                .join(CorkboardEdge, CorkboardEdge.id == ThreadWatch.edge_id)
                .join(Corkboard, Corkboard.id == CorkboardEdge.corkboard_id)
                .where(
                    Corkboard.case_id == case_id,
                    ThreadWatchRun.outcome == "candidate_evidence",
                )
                .order_by(ThreadWatchRun.created_at.desc(), ThreadWatchRun.id.desc())
                .limit(50)
            ).all()
            return {
                "recheck_scope": (
                    "Case Findings and later watched-edge candidates are listed separately; "
                    "the receipt does not assert that any candidate changes any Finding."
                ),
                "findings": [
                    {
                        "id": finding.id,
                        "title": finding.title,
                        "path": finding.path,
                        "updated_at": _timestamp(finding.updated_at),
                    }
                    for finding in findings
                ],
                "candidate_runs": [_run_dict(run) for run in candidate_runs],
            }
