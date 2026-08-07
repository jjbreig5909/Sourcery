import json
from copy import deepcopy
from pathlib import Path

import pytest

from sourcery.feeds import configure_feed, load_feed_seed
from sourcery.jobs import JobQueue
from sourcery.repository import Repository


SEED_PATH = Path("cases/federal-register-2025/seed.json")


def test_federal_register_seed_is_bounded_and_approved():
    seed = load_feed_seed(SEED_PATH)

    assert seed["schema_version"] == 1
    assert seed["case"]["source_policy"]["approved_hosts"] == [
        "www.federalregister.gov",
        "www.govinfo.gov",
    ]
    assert seed["feed"] == {
        "connector": "federal_register",
        "api_url": "https://www.federalregister.gov/api/v1/documents.json",
        "pdf_hosts": ["www.govinfo.gov"],
        "publication_date_gte": "2025-01-01",
        "publication_date_lte": "2025-01-15",
        "order": "oldest",
        "max_documents": 1000,
        "poll_interval_seconds": 86400,
    }


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda seed: seed["feed"].update(connector="unknown"), "Unsupported feed connector"),
        (lambda seed: seed["feed"].update(api_url="http://www.federalregister.gov/api/v1/documents.json"), "HTTPS"),
        (lambda seed: seed["feed"].update(api_url="https://example.test/documents.json"), "discovery host"),
        (lambda seed: seed["feed"].update(pdf_hosts=["example.test"]), "PDF host"),
        (lambda seed: seed["feed"].update(document_type="RULE"), "document_type"),
        (lambda seed: seed["feed"].update(publication_date_gte="2025-02-01"), "date window"),
        (lambda seed: seed["feed"].update(max_documents=1001), "between 1 and 1000"),
        (lambda seed: seed["feed"].update(poll_interval_seconds=299), "at least 300"),
    ],
)
def test_feed_seed_rejects_scope_drift(tmp_path, change, message):
    seed = deepcopy(load_feed_seed(SEED_PATH))
    change(seed)
    candidate = tmp_path / "seed.json"
    candidate.write_text(json.dumps(seed), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_feed_seed(candidate)


def test_feed_configuration_is_idempotent(database):
    repository = Repository(database)
    queue = JobQueue(database)

    first = configure_feed(SEED_PATH, repository=repository, queue=queue)
    second = configure_feed(SEED_PATH, repository=repository, queue=queue)

    assert second["case_id"] == first["case_id"]
    assert second["source_id"] == first["source_id"]
    assert second["feed_id"] == first["feed_id"]
    assert first["created"] is True
    assert second["created"] is False
    assert second["connector"] == "federal_register"
    assert second["next_poll_at"] is not None


def test_optional_presidential_documents_filter_is_preserved_in_configuration(database, tmp_path):
    seed = deepcopy(load_feed_seed(SEED_PATH))
    seed["feed"]["document_type"] = "PRESDOCU"
    path = tmp_path / "presidential-documents.json"
    path.write_text(json.dumps(seed), encoding="utf-8")

    configured = configure_feed(path, repository=Repository(database), queue=JobQueue(database))

    assert configured["configuration"]["document_type"] == "PRESDOCU"
