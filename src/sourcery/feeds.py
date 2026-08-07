import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


FEDERAL_REGISTER_API_HOST = "www.federalregister.gov"
FEDERAL_REGISTER_PDF_HOST = "www.govinfo.gov"
FEDERAL_REGISTER_DOCUMENT_TYPES = {"PRESDOCU"}


def _https_host(value: str, *, label: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https":
        raise ValueError(f"{label} must use HTTPS")
    if parsed.username or parsed.password or parsed.port:
        raise ValueError(f"{label} must not contain credentials or an explicit port")
    if not parsed.hostname:
        raise ValueError(f"{label} requires a hostname")
    return parsed.hostname.lower()


def load_feed_seed(path) -> dict:
    seed = json.loads(Path(path).read_text(encoding="utf-8"))
    if seed.get("schema_version") != 1:
        raise ValueError("Unsupported feed seed schema")
    case = seed.get("case") or {}
    source = seed.get("source") or {}
    feed = seed.get("feed") or {}
    if not case.get("name") or not case.get("purpose"):
        raise ValueError("Feed seed Case requires a name and purpose")
    if not source.get("name") or not source.get("publisher") or not source.get("source_page_url"):
        raise ValueError("Feed seed Source requires a name, publisher, and source page URL")
    approved_hosts = case.get("source_policy", {}).get("approved_hosts") or []
    if approved_hosts != [FEDERAL_REGISTER_API_HOST, FEDERAL_REGISTER_PDF_HOST]:
        raise ValueError("Federal Register feed requires the exact approved discovery and PDF hosts")
    if feed.get("connector") != "federal_register":
        raise ValueError("Unsupported feed connector")
    if _https_host(feed.get("api_url", ""), label="Federal Register API URL") != FEDERAL_REGISTER_API_HOST:
        raise ValueError("Federal Register discovery host is not approved")
    if urlparse(feed["api_url"]).path != "/api/v1/documents.json":
        raise ValueError("Federal Register API path is not approved")
    pdf_hosts = feed.get("pdf_hosts")
    if pdf_hosts != [FEDERAL_REGISTER_PDF_HOST]:
        raise ValueError("Federal Register PDF host is not approved")
    try:
        start = date.fromisoformat(feed["publication_date_gte"])
        end = date.fromisoformat(feed["publication_date_lte"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Federal Register feed requires ISO publication dates") from error
    if start > end:
        raise ValueError("Federal Register date window is reversed")
    if feed.get("order") not in {"oldest", "newest"}:
        raise ValueError("Federal Register order must be oldest or newest")
    document_type = feed.get("document_type")
    if document_type is not None and document_type not in FEDERAL_REGISTER_DOCUMENT_TYPES:
        raise ValueError("Federal Register document_type must be one approved value")
    maximum = feed.get("max_documents")
    if not isinstance(maximum, int) or isinstance(maximum, bool) or not 1 <= maximum <= 1000:
        raise ValueError("Federal Register max_documents must be between 1 and 1000")
    interval = feed.get("poll_interval_seconds")
    if not isinstance(interval, int) or isinstance(interval, bool) or interval < 300:
        raise ValueError("Feed poll interval must be at least 300 seconds")
    _https_host(source["source_page_url"], label="Source page URL")
    return seed


def configure_feed(path, *, repository, queue) -> dict:
    seed = load_feed_seed(path)
    case = repository.create_case(**seed["case"])
    source = repository.create_source(case_id=case["id"], **seed["source"])
    feed = seed["feed"]
    configured = queue.configure_feed(
        source_id=source["id"],
        connector=feed["connector"],
        configuration={
            key: value
            for key, value in feed.items()
            if key not in {"connector", "poll_interval_seconds"}
        },
        poll_interval_seconds=feed["poll_interval_seconds"],
    )
    return {
        "case_id": case["id"],
        "source_id": source["id"],
        **configured,
    }
