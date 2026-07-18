import hashlib
import json
import os
from pathlib import Path

import httpx
import yaml

from sourcery.config import get_settings
from sourcery.database import Database
from sourcery.repository import Repository


CASE_SLUG = "federal-reserve-monetary-policy-reports-2016-2026"
FINDING_TITLE = "From transitory bottlenecks to uneven disinflation"


def verify():
    settings = get_settings()
    repository = Repository(Database(settings.database_url), base_url=settings.base_url)
    case = next((case for case in repository.list_cases() if case["slug"] == CASE_SLUG), None)
    assert case is not None, "First Spell Case is missing"
    coverage = repository.get_case_coverage(case["id"])
    assert coverage["known_documents"] == 20
    assert coverage["processed_documents"] == 20
    assert coverage["failed_captures"] == 0
    assert coverage["searchable_pages"] > 0

    assets = [settings.raw_dir / asset["storage_path"] for asset in repository.list_case_assets(case["id"])]
    assert len(assets) == 20
    for asset in assets:
        assert hashlib.sha256(asset.read_bytes()).hexdigest() == asset.stem
        assert os.stat(asset).st_mode & 0o777 == 0o444

    finding_result = next(
        result
        for result in repository.search(case_id=case["id"], query="transitory bottlenecks uneven disinflation", limit=10)
        if result["result_type"] == "finding" and result["title"] == FINDING_TITLE
    )
    finding_path = settings.findings_dir / finding_result["path"]
    markdown = finding_path.read_text(encoding="utf-8")
    front_matter = yaml.safe_load(markdown.split("---", 2)[1])
    assert len(front_matter["citations"]) == 5
    assert os.stat(finding_path).st_mode & 0o777 == 0o644

    with httpx.Client(follow_redirects=True, timeout=30, trust_env=False) as client:
        assert client.get(f"{settings.base_url}/healthz").status_code == 200
        for citation in front_matter["citations"]:
            page = repository.get_page(citation["page_id"])
            assert page is not None
            assert page["document_id"] == citation["document_id"]
            assert page["asset_sha256"] == citation["asset_sha256"]
            provenance = repository.inspect_provenance(page["document_id"])
            assert provenance["asset"]["sha256"] == citation["asset_sha256"]
            assert client.get(page["lightbox_url"], params={"q": "inflation"}).status_code == 200
            asset_response = client.get(page["asset_url"])
            assert asset_response.status_code == 200
            assert asset_response.headers["content-type"].startswith("application/pdf")

    print(json.dumps({
        "case_id": case["id"],
        "coverage": coverage,
        "verified_assets": len(assets),
        "verified_citations": len(front_matter["citations"]),
        "finding": str(finding_path),
    }, indent=2))


if __name__ == "__main__":
    verify()
