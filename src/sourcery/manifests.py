import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


def load_manifest(path):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported Case manifest schema")
    case = manifest.get("case") or {}
    documents = manifest.get("documents") or []
    if not case.get("name") or not case.get("purpose"):
        raise ValueError("Case manifest requires a name and purpose")
    if not 1 <= len(documents) <= 50:
        raise ValueError("A manual M0 manifest must contain between 1 and 50 documents")
    approved_hosts = {host.lower() for host in case.get("source_policy", {}).get("approved_hosts", [])}
    approved_prefixes = tuple(case.get("source_policy", {}).get("approved_path_prefixes", ["/"]))
    urls = set()
    titles = set()
    for document in documents:
        url = document.get("url", "")
        title = document.get("title", "").strip()
        parsed = urlparse(url)
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in approved_hosts:
            raise ValueError(f"Document URL is outside the approved HTTPS hosts: {url}")
        if not parsed.path.startswith(approved_prefixes) or not parsed.path.lower().endswith(".pdf"):
            raise ValueError(f"Document URL is outside approved PDF paths: {url}")
        if not title or title in titles or url in urls:
            raise ValueError("Document titles and URLs must be present and unique")
        if document.get("source_date"):
            date.fromisoformat(document["source_date"])
        urls.add(url)
        titles.add(title)
    return manifest
