from sourcery.repository import Repository


def test_create_case_returns_stable_identifier_and_round_trips(database):
    repository = Repository(database)

    created = repository.create_case(
        name="Federal Reserve Monetary Policy Reports",
        purpose="Trace changes in the Federal Reserve's inflation assessment.",
        research_questions=["How did the explanation of inflation change?"],
        source_policy={"approved_hosts": ["www.federalreserve.gov"]},
    )

    assert created["id"].startswith("case_")
    assert created["slug"] == "federal-reserve-monetary-policy-reports"
    assert repository.get_case(created["id"]) == created
