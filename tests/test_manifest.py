from pathlib import Path

from sourcery.manifests import load_manifest


def test_first_case_manifest_is_bounded_unique_and_official():
    path = Path("cases/fed-monetary-policy-2016-2026/seed.json")

    manifest = load_manifest(path)

    assert len(manifest["documents"]) == 20
    assert manifest["case"]["source_policy"]["approved_hosts"] == ["www.federalreserve.gov"]
    assert len({document["url"] for document in manifest["documents"]}) == 20
    assert len({document["title"] for document in manifest["documents"]}) == 20
    assert all(document["url"].startswith("https://www.federalreserve.gov/") for document in manifest["documents"])
    assert all(document["url"].endswith("_mprfullreport.pdf") for document in manifest["documents"])
    assert manifest["research_fixture"]["question"].endswith("2024?")
