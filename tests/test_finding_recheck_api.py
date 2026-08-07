from fastapi.testclient import TestClient

from sourcery.compounds import StaleFindingRecheckError
from sourcery.web import create_app


class FakeRepository:
    pass


class FakeCorkboardService:
    pass


class FakeCompoundsService:
    def __init__(self, *, stale=False):
        self.stale = stale
        self.calls = []

    def decide_finding_recheck(self, **kwargs):
        self.calls.append(kwargs)
        if self.stale:
            raise StaleFindingRecheckError("Finding changed after this proposal; submit a replacement proposal")
        return {
            "finding_id": kwargs["finding_id"],
            "proposal_id": kwargs["proposal_id"],
            "outcome": kwargs["outcome"],
            "applied_content_sha256": "receipt" if kwargs["outcome"] == "accepted" else None,
        }


def _client(service):
    return TestClient(
        create_app(
            FakeRepository(),
            raw_dir=".",
            corkboard_service=FakeCorkboardService(),
            compounds_service=service,
        )
    )


def test_browser_route_accepts_a_finding_recheck_with_reviewer_and_note():
    service = FakeCompoundsService()

    response = _client(service).post(
        "/api/findings/finding_fixture/rechecks/proposal_fixture/decisions",
        json={"outcome": "accepted", "reviewer": "Jeff", "decision_note": "Evidence strengthens the assessment."},
    )

    assert response.status_code == 200
    assert response.json() == {
        "finding_id": "finding_fixture",
        "proposal_id": "proposal_fixture",
        "outcome": "accepted",
        "applied_content_sha256": "receipt",
    }
    assert service.calls == [{
        "finding_id": "finding_fixture",
        "proposal_id": "proposal_fixture",
        "outcome": "accepted",
        "reviewer": "Jeff",
        "decision_note": "Evidence strengthens the assessment.",
    }]


def test_browser_route_records_rejection_without_applying_markdown():
    service = FakeCompoundsService()

    response = _client(service).post(
        "/api/findings/finding_fixture/rechecks/proposal_fixture/decisions",
        json={"outcome": "rejected", "reviewer": "Jeff", "decision_note": "Not enough independent support."},
    )

    assert response.status_code == 200
    assert response.json()["outcome"] == "rejected"
    assert response.json()["applied_content_sha256"] is None
    assert service.calls[0]["outcome"] == "rejected"


def test_browser_route_maps_a_stale_recheck_to_conflict():
    response = _client(FakeCompoundsService(stale=True)).post(
        "/api/findings/finding_fixture/rechecks/proposal_fixture/decisions",
        json={"outcome": "accepted", "reviewer": "Jeff", "decision_note": "Apply it."},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Finding changed after this proposal; submit a replacement proposal"}
