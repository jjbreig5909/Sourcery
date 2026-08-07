"""Pure validation and proposal construction for metadata-only source scouting.

This module deliberately has no database, queue, HTTP, intake, or extractor
dependencies. A caller may use its output to request human approval, but not to
acquire documents.
"""

import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import select

from sourcery.ids import new_id
from sourcery.models import Case, CollectionProposal, Source, SourceFeed, SourceScoutWatch, utcnow


FEDERAL_REGISTER_API_HOST = "www.federalregister.gov"
FEDERAL_REGISTER_PDF_HOST = "www.govinfo.gov"
FEDERAL_REGISTER_API_PATH = "/api/v1/documents.json"
PRESIDENTIAL_DOCUMENT_TYPE = "PRESDOCU"
MAX_DOCUMENTS = 1000
MIN_POLL_INTERVAL_SECONDS = 300
MAX_DISCOVERY_REQUEST_URLS = 20
MAX_DISCOVERY_SAMPLE = 10


def _canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _fingerprint(value: object) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _https_url(value: str, *, label: str, host: str, path: str | None = None) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an HTTPS URL")
    parsed = urlparse(value)
    if parsed.scheme != "https":
        raise ValueError(f"{label} must use HTTPS")
    if parsed.username or parsed.password or parsed.port:
        raise ValueError(f"{label} must not contain credentials or an explicit port")
    if (parsed.hostname or "").lower() != host:
        raise ValueError(f"{label} host is not approved")
    if path is not None and parsed.path != path:
        raise ValueError(f"{label} path is not approved")
    return value


def _bounded_text(value: object, *, label: str, maximum: int) -> str:
    if not isinstance(value, str) or not (text := value.strip()):
        raise ValueError(f"{label} is required")
    if len(text) > maximum:
        raise ValueError(f"{label} must not exceed {maximum} characters")
    return text


def _as_date(value: object, *, label: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label} must be an ISO date") from error


def _validate_case_spec(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Proposal Case spec is required")
    questions = value.get("research_questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= 10:
        raise ValueError("Proposal Case requires 1 to 10 research questions")
    approved_hosts = value.get("source_policy", {}).get("approved_hosts")
    if approved_hosts != [FEDERAL_REGISTER_API_HOST, FEDERAL_REGISTER_PDF_HOST]:
        raise ValueError("Proposal Case requires exact approved Federal Register and GovInfo hosts")
    return {
        "name": _bounded_text(value.get("name"), label="Proposal Case name", maximum=200),
        "purpose": _bounded_text(value.get("purpose"), label="Proposal Case purpose", maximum=2000),
        "research_questions": [
            _bounded_text(question, label="Proposal research question", maximum=1000)
            for question in questions
        ],
        "source_policy": {"approved_hosts": list(approved_hosts)},
    }


def _validate_source_spec(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Proposal Source spec is required")
    source_page_url = _https_url(
        value.get("source_page_url"),
        label="Proposal source page URL",
        host=FEDERAL_REGISTER_API_HOST,
    )
    return {
        "name": _bounded_text(value.get("name"), label="Proposal Source name", maximum=200),
        "publisher": _bounded_text(value.get("publisher"), label="Proposal Source publisher", maximum=300),
        "source_type": _bounded_text(value.get("source_type"), label="Proposal Source type", maximum=100),
        "source_page_url": source_page_url,
    }


def _validate_feed_spec(value: object, *, require_interval: bool) -> dict:
    if not isinstance(value, dict):
        raise ValueError("Federal Register Scout watch requires a feed specification")
    if value.get("connector") != "federal_register":
        raise ValueError("Scout connector must be federal_register")
    _https_url(
        value.get("api_url"),
        label="Federal Register API URL",
        host=FEDERAL_REGISTER_API_HOST,
        path=FEDERAL_REGISTER_API_PATH,
    )
    if value.get("pdf_hosts") != [FEDERAL_REGISTER_PDF_HOST]:
        raise ValueError("Federal Register Scout requires the exact approved GovInfo PDF host")
    if value.get("document_type") != PRESIDENTIAL_DOCUMENT_TYPE:
        raise ValueError("Federal Register Scout requires the Presidential Documents filter")
    start = _as_date(value.get("publication_date_gte"), label="Scout publication_date_gte")
    end = _as_date(value.get("publication_date_lte"), label="Scout publication_date_lte")
    if start > end:
        raise ValueError("Scout publication date window is reversed")
    if start <= date(2025, 1, 15):
        raise ValueError("Scout date window must be later than the opening 2025 Federal Register Case")
    if end.year != 2025:
        raise ValueError("Scout date window must stay within 2025")
    maximum = value.get("max_documents")
    if not isinstance(maximum, int) or isinstance(maximum, bool) or not 1 <= maximum <= MAX_DOCUMENTS:
        raise ValueError("Scout max_documents must be between 1 and 1000")
    if value.get("order") not in {"oldest", "newest"}:
        raise ValueError("Scout order must be oldest or newest")
    result = {
        "connector": "federal_register",
        "api_url": value["api_url"],
        "pdf_hosts": [FEDERAL_REGISTER_PDF_HOST],
        "document_type": PRESIDENTIAL_DOCUMENT_TYPE,
        "publication_date_gte": start.isoformat(),
        "publication_date_lte": end.isoformat(),
        "order": value["order"],
        "max_documents": maximum,
    }
    if require_interval:
        interval = value.get("poll_interval_seconds")
        if not isinstance(interval, int) or isinstance(interval, bool) or interval < MIN_POLL_INTERVAL_SECONDS:
            raise ValueError("Scout poll interval must be at least 300 seconds")
        result["poll_interval_seconds"] = interval
    return result


def validate_scout_watch(value: object) -> dict:
    """Validate and normalize a checked-in metadata-only Scout watch."""
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise ValueError("Unsupported Scout watch schema")
    watch = value.get("watch")
    proposal = value.get("proposal")
    if not isinstance(watch, dict) or not isinstance(proposal, dict):
        raise ValueError("Scout watch requires watch and proposal objects")
    feed = _validate_feed_spec(watch, require_interval=True)
    normalized = {
        "schema_version": 1,
        "watch": {
            "name": _bounded_text(watch.get("name"), label="Scout watch name", maximum=200),
            **feed,
        },
        "proposal": {
            "case": _validate_case_spec(proposal.get("case")),
            "source": _validate_source_spec(proposal.get("source")),
            "rationale": _bounded_text(proposal.get("rationale"), label="Proposal rationale", maximum=2000),
        },
    }
    return normalized


def load_scout_watch(path: str | Path) -> dict:
    return validate_scout_watch(json.loads(Path(path).read_text(encoding="utf-8")))


def scout_watch_fingerprint(watch: dict) -> str:
    """Return a stable configuration fingerprint, excluding human rationale."""
    normalized = validate_scout_watch(watch)
    return _fingerprint({"watch": normalized["watch"], "proposal": {
        "case": normalized["proposal"]["case"],
        "source": normalized["proposal"]["source"],
    }})


def _normalized_document(value: object, *, index: int) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"Discovery document {index} must be an object")
    external_id = _bounded_text(value.get("external_id"), label=f"Discovery document {index} external_id", maximum=200)
    title = _bounded_text(value.get("title"), label=f"Discovery document {index} title", maximum=1000)
    source_date = _as_date(value.get("source_date"), label=f"Discovery document {index} source_date")
    url = _https_url(value.get("url"), label=f"Discovery document {index} PDF URL", host=FEDERAL_REGISTER_PDF_HOST)
    referrer = _https_url(value.get("referrer"), label=f"Discovery document {index} HTML receipt URL", host=FEDERAL_REGISTER_API_HOST)
    return {"external_id": external_id, "title": title, "source_date": source_date.isoformat(), "url": url, "referrer": referrer}


def build_discovery_receipt(
    watch: dict,
    *,
    reported_count: int,
    request_urls: list[str] | tuple[str, ...],
    documents: list[dict] | tuple[dict, ...],
    observed_at: datetime | str,
) -> dict:
    """Build a bounded receipt from already-discovered metadata; never fetches bytes."""
    normalized = validate_scout_watch(watch)
    feed = normalized["watch"]
    if not isinstance(reported_count, int) or isinstance(reported_count, bool) or reported_count < 0:
        raise ValueError("Discovery reported_count must be a non-negative integer")
    if len(request_urls) > MAX_DISCOVERY_REQUEST_URLS:
        raise ValueError("Discovery receipt has too many request URLs")
    urls = [
        _https_url(url, label="Discovery request URL", host=FEDERAL_REGISTER_API_HOST, path=FEDERAL_REGISTER_API_PATH)
        for url in request_urls
    ]
    if len(documents) > feed["max_documents"]:
        raise ValueError("Discovery documents exceed approved document cap")
    normalized_documents = [_normalized_document(item, index=index) for index, item in enumerate(documents, start=1)]
    external_ids = [item["external_id"] for item in normalized_documents]
    if len(set(external_ids)) != len(external_ids):
        raise ValueError("Discovery documents must have unique external IDs")
    for item in normalized_documents:
        source_date = date.fromisoformat(item["source_date"])
        if not date.fromisoformat(feed["publication_date_gte"]) <= source_date <= date.fromisoformat(feed["publication_date_lte"]):
            raise ValueError("Discovery document date is outside the approved window")
    if isinstance(observed_at, datetime):
        if observed_at.tzinfo is None:
            raise ValueError("Discovery observed_at must be timezone-aware")
        observed = observed_at.astimezone(timezone.utc).isoformat()
    elif isinstance(observed_at, str):
        try:
            parsed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("Discovery observed_at must be an ISO timestamp") from error
        if parsed.tzinfo is None:
            raise ValueError("Discovery observed_at must be timezone-aware")
        observed = parsed.astimezone(timezone.utc).isoformat()
    else:
        raise ValueError("Discovery observed_at must be an ISO timestamp")
    return {
        "observed_at": observed,
        "reported_count": reported_count,
        "discovered_count": len(normalized_documents),
        "request_urls": urls,
        "sample": [
            {key: item[key] for key in ("external_id", "title", "source_date", "url", "referrer")}
            for item in normalized_documents[:MAX_DISCOVERY_SAMPLE]
        ],
    }


def build_collection_proposal(
    watch: dict,
    *,
    reported_count: int,
    request_urls: list[str] | tuple[str, ...],
    documents: list[dict] | tuple[dict, ...],
    observed_at: datetime | str,
) -> dict:
    """Return only an approval proposal; it cannot initiate acquisition."""
    normalized = validate_scout_watch(watch)
    receipt = build_discovery_receipt(
        normalized,
        reported_count=reported_count,
        request_urls=request_urls,
        documents=documents,
        observed_at=observed_at,
    )
    feed_spec = _validate_feed_spec(normalized["watch"], require_interval=True)
    proposal_spec = {
        "connector": "federal_register",
        "case": normalized["proposal"]["case"],
        "source": normalized["proposal"]["source"],
        "feed": feed_spec,
    }
    return {
        "watch_fingerprint": scout_watch_fingerprint(normalized),
        "proposal_fingerprint": _fingerprint(proposal_spec),
        "state": "pending",
        "rationale": normalized["proposal"]["rationale"],
        "case_spec": proposal_spec["case"],
        "source_spec": proposal_spec["source"],
        "feed_spec": proposal_spec["feed"],
        "discovery_receipt": receipt,
    }


def validate_collection_specs(*, case_spec: dict, source_spec: dict, feed_spec: dict) -> dict:
    """Revalidate immutable proposal specs immediately before materialization."""
    return {
        "case": _validate_case_spec(case_spec),
        "source": _validate_source_spec(source_spec),
        "feed": _validate_feed_spec(feed_spec, require_interval=True),
    }


def _utc(value=None):
    return value or utcnow()


def _watch_dict(watch: SourceScoutWatch, *, created: bool = False) -> dict:
    return {
        "watch_id": watch.id, "name": watch.name, "connector": watch.connector,
        "configuration": watch.configuration, "fingerprint": watch.fingerprint,
        "enabled": watch.enabled, "poll_interval_seconds": watch.poll_interval_seconds,
        "next_poll_at": watch.next_poll_at.isoformat(),
        "last_polled_at": watch.last_polled_at.isoformat() if watch.last_polled_at else None,
        "last_succeeded_at": watch.last_succeeded_at.isoformat() if watch.last_succeeded_at else None,
        "last_error": watch.last_error, "created": created,
    }


def _proposal_dict(proposal: CollectionProposal, *, created: bool = False) -> dict:
    return {
        "proposal_id": proposal.id, "watch_id": proposal.watch_id, "connector": proposal.connector,
        "fingerprint": proposal.fingerprint, "state": proposal.state,
        "case_spec": proposal.case_spec, "source_spec": proposal.source_spec, "feed_spec": proposal.feed_spec,
        "rationale": proposal.rationale, "discovery_receipt": proposal.discovery_receipt,
        "reviewer": proposal.reviewer, "decision_note": proposal.decision_note,
        "decided_at": proposal.decided_at.isoformat() if proposal.decided_at else None,
        "case_id": proposal.case_id, "created": created,
    }


class CollectionScoutService:
    """Persist metadata-only Scout watches and human-gated collection proposals."""

    def __init__(self, database, repository):
        self.database, self.repository = database, repository

    def configure_watch(self, path, *, now=None) -> dict:
        watch = load_scout_watch(path)
        fingerprint = scout_watch_fingerprint(watch)
        configured_at = _utc(now)
        with self.database.session() as session:
            existing = session.scalar(select(SourceScoutWatch).where(SourceScoutWatch.fingerprint == fingerprint))
            if existing is not None:
                return _watch_dict(existing)
            row = SourceScoutWatch(
                id=new_id("scoutwatch"), name=watch["watch"]["name"], connector=watch["watch"]["connector"],
                configuration=watch, fingerprint=fingerprint, enabled=True,
                poll_interval_seconds=watch["watch"]["poll_interval_seconds"], next_poll_at=configured_at,
                created_at=configured_at, updated_at=configured_at,
            )
            session.add(row); session.flush()
            return _watch_dict(row, created=True)

    def get_watch(self, watch_id: str) -> dict | None:
        with self.database.session() as session:
            row = session.get(SourceScoutWatch, watch_id)
            return _watch_dict(row) if row else None

    def list_watches(self, *, limit=50) -> list[dict]:
        with self.database.session() as session:
            rows = session.scalars(select(SourceScoutWatch).order_by(SourceScoutWatch.created_at.desc()).limit(min(max(limit, 1), 50))).all()
            return [_watch_dict(row) for row in rows]

    def run_federal_register_watch(self, watch_id: str, *, connector, now=None) -> dict:
        watch = self.get_watch(watch_id)
        if watch is None:
            raise KeyError(f"Unknown Scout watch: {watch_id}")
        if watch["connector"] != "federal_register":
            raise ValueError("Unsupported Scout connector")
        try:
            batch = connector.discover(watch["configuration"]["watch"])
            proposal = build_collection_proposal(
                watch["configuration"], reported_count=batch.reported_count,
                request_urls=list(batch.request_urls), documents=list(batch.documents), observed_at=_utc(now),
            )
            recorded = self.record_proposal(watch_id, proposal, now=now)
        except Exception as error:
            self.record_watch_poll(watch_id, error=str(error), now=now)
            raise
        self.record_watch_poll(watch_id, now=now)
        return {"watch_id": watch_id, "proposal": recorded, "reported_documents": batch.reported_count,
                "discovered_documents": len(batch.documents), "request_urls": list(batch.request_urls)}

    def record_proposal(self, watch_id: str, proposal: dict, *, now=None) -> dict:
        created_at = _utc(now)
        with self.database.session() as session:
            existing = session.scalar(select(CollectionProposal).where(CollectionProposal.fingerprint == proposal["proposal_fingerprint"]))
            if existing is not None:
                return _proposal_dict(existing)
            row = CollectionProposal(
                id=new_id("collectionproposal"), watch_id=watch_id, connector="federal_register",
                fingerprint=proposal["proposal_fingerprint"], case_spec=proposal["case_spec"],
                source_spec=proposal["source_spec"], feed_spec=proposal["feed_spec"],
                rationale=proposal["rationale"], discovery_receipt=proposal["discovery_receipt"], state="pending",
                created_at=created_at, updated_at=created_at,
            )
            session.add(row); session.flush()
            return _proposal_dict(row, created=True)

    def record_watch_poll(self, watch_id: str, *, error=None, now=None) -> dict:
        polled_at = _utc(now)
        with self.database.session() as session:
            row = session.get(SourceScoutWatch, watch_id)
            if row is None: raise KeyError(f"Unknown Scout watch: {watch_id}")
            row.last_polled_at = polled_at; row.last_error = error[:8000] if error else None
            if error is None: row.last_succeeded_at = polled_at
            row.updated_at = polled_at; session.flush()
            return _watch_dict(row)

    def list_proposals(self, *, state=None, limit=50) -> list[dict]:
        with self.database.session() as session:
            stmt = select(CollectionProposal)
            if state is not None:
                if state not in {"pending", "accepted", "rejected"}: raise ValueError("Unsupported proposal state")
                stmt = stmt.where(CollectionProposal.state == state)
            rows = session.scalars(stmt.order_by(CollectionProposal.created_at.desc()).limit(min(max(limit, 1), 50))).all()
            return [_proposal_dict(row) for row in rows]

    def get_proposal(self, proposal_id: str) -> dict | None:
        with self.database.session() as session:
            row = session.get(CollectionProposal, proposal_id)
            return _proposal_dict(row) if row else None

    def decide_proposal(self, *, proposal_id: str, outcome: str, reviewer: str, decision_note: str, now=None) -> dict:
        if outcome not in {"accepted", "rejected"}: raise ValueError("Unsupported proposal decision")
        reviewer, decision_note = reviewer.strip(), decision_note.strip()
        if not reviewer or not decision_note: raise ValueError("Reviewer and decision note are required")
        decided_at = _utc(now)
        with self.database.session() as session:
            proposal = session.scalar(select(CollectionProposal).where(CollectionProposal.id == proposal_id).with_for_update())
            if proposal is None: raise ValueError(f"Unknown collection proposal: {proposal_id}")
            if proposal.state != "pending":
                if proposal.state == outcome and proposal.reviewer == reviewer and proposal.decision_note == decision_note:
                    return _proposal_dict(proposal)
                raise ValueError("Collection proposal already has a terminal decision")
            proposal.reviewer, proposal.decision_note, proposal.decided_at = reviewer, decision_note, decided_at
            if outcome == "rejected":
                proposal.state = "rejected"; proposal.updated_at = decided_at; session.flush(); return _proposal_dict(proposal)
            specs = validate_collection_specs(case_spec=proposal.case_spec, source_spec=proposal.source_spec, feed_spec=proposal.feed_spec)
            slug = re.sub(r"[^a-z0-9]+", "-", specs["case"]["name"].lower()).strip("-")
            case = session.scalar(select(Case).where(Case.slug == slug).with_for_update())
            if case is None:
                case = Case(id=new_id("case"), slug=slug, **specs["case"]); session.add(case); session.flush()
            source = session.scalar(select(Source).where(Source.case_id == case.id, Source.source_page_url == specs["source"]["source_page_url"]).with_for_update())
            if source is None:
                source = Source(id=new_id("src"), case_id=case.id, **specs["source"]); session.add(source); session.flush()
            feed = session.scalar(select(SourceFeed).where(SourceFeed.source_id == source.id).with_for_update())
            configuration = {key: value for key, value in specs["feed"].items() if key not in {"connector", "poll_interval_seconds"}}
            if feed is None:
                feed = SourceFeed(id=new_id("feed"), source_id=source.id, connector="federal_register", configuration=configuration,
                                  enabled=True, poll_interval_seconds=specs["feed"]["poll_interval_seconds"], next_poll_at=decided_at,
                                  created_at=decided_at, updated_at=decided_at); session.add(feed)
            elif (feed.connector, feed.configuration, feed.poll_interval_seconds) != ("federal_register", configuration, specs["feed"]["poll_interval_seconds"]):
                raise ValueError("Existing feed configuration differs; approved source scope cannot change implicitly")
            proposal.state, proposal.case_id, proposal.updated_at = "accepted", case.id, decided_at
            session.flush(); return _proposal_dict(proposal)
