from pathlib import Path

from fastapi.testclient import TestClient

from m1_fixture import FDA_PAGE_ID, FEDERAL_REGISTER_FINDING_ID, seed_federal_register_control
from sourcery.jobs import JobQueue
from sourcery.web import create_app


def _client(context, tmp_path):
    return TestClient(
        create_app(
            context.repository,
            raw_dir=tmp_path,
            operations=JobQueue(context.database),
            investigation_service=context.service,
        )
    )


def _create_thread(client, case_id, *, title="Browser Thread"):
    response = client.post(
        f"/api/cases/{case_id}/threads",
        json={
            "title": title,
            "inquiry": "Can a normal investigator complete the M1 path in the browser?",
            "actor": "browser-test",
        },
    )
    assert response.status_code == 201
    return response.json()["thread"]["id"]


def _append_referenced_read(client, thread_id, *, expected_revision_number=0):
    response = client.post(
        f"/api/threads/{thread_id}/current-reads",
        json={
            "expected_revision_number": expected_revision_number,
            "assessment": "The browser can record a bounded Current Read with an exact source reference.",
            "uncertainty_summary": "The fixture proves the M1 flow, not a broader evidence workflow.",
            "next_move": "Decide whether the bounded test Thread should resolve.",
            "change_reason": "Record the browser-path assessment.",
            "authoring_actor": "browser-test",
            "references": [{"page_id": FDA_PAGE_ID, "note": "Exact fixture Page.", "display_order": 0}],
        },
    )
    assert response.status_code == 201
    return response.json()["current_read"]


def test_browser_threads_lens_starts_threads_sections_and_home_lists_working_cases(database, tmp_path):
    context = seed_federal_register_control(database)
    client = _client(context, tmp_path)
    _create_thread(client, context.case_id, title="Working browser Thread")

    home = client.get("/")
    threads = client.get(f"/cases/{context.case_id}/threads")

    assert home.status_code == 200
    assert "Cases currently being worked." in home.text
    assert "Federal Register — Opening 2025" in home.text
    assert f'href="/cases/{context.case_id}/threads"' in home.text
    assert threads.status_code == 200
    assert 'id="new-thread"' in threads.text
    assert 'data-investigation-form="thread-create"' in threads.text
    assert f'data-endpoint="/api/cases/{context.case_id}/threads"' in threads.text
    assert "What are we trying to learn?" in threads.text
    assert "Organize it" in threads.text
    assert "Add a Section" in threads.text
    assert 'data-investigation-form="section-create"' in threads.text
    assert "/static/investigation.js" in threads.text


def test_browser_thread_surface_exposes_current_read_state_resolution_and_reopen_controls(database, tmp_path):
    context = seed_federal_register_control(database)
    client = _client(context, tmp_path)
    thread_id = _create_thread(client, context.case_id)
    read = _append_referenced_read(client, thread_id)

    active_page = client.get(f"/threads/{thread_id}")

    assert active_page.status_code == 200
    assert "Record a new Current Read" in active_page.text
    assert "Add one exact reference" in active_page.text
    assert 'data-investigation-form="current-read"' in active_page.text
    assert "Ask for a genuine Waiting decision" in active_page.text
    assert "Accept a Resolution" in active_page.text
    assert "Mark this Thread Dead" in active_page.text
    assert "Connect another Thread" in active_page.text
    assert "Record Finding contribution" in active_page.text
    assert "Organize this Thread" in active_page.text

    waiting = client.post(
        f"/api/threads/{thread_id}/state-changes",
        json={
            "expected_state": "active",
            "new_state": "waiting",
            "reason": "The investigator needs to make the bounded-resolution decision.",
            "actor": "browser-test",
            "requested_input": "Decide whether the cited Page supports this bounded M1 test.",
            "decline_consequence": "The Thread remains unresolved with its Current Read intact.",
            "recommendation": "Inspect the Lightbox receipt first.",
        },
    )
    assert waiting.status_code == 201
    waiting_page = client.get(f"/threads/{thread_id}")
    assert "Waiting for a specific input" in waiting_page.text
    assert "Decide whether the cited Page supports this bounded M1 test." in waiting_page.text
    assert "Resume Active work" in waiting_page.text

    resumed = client.post(
        f"/api/threads/{thread_id}/state-changes",
        json={
            "expected_state": "waiting",
            "new_state": "active",
            "reason": "The investigator supplied the requested decision.",
            "actor": "browser-test",
        },
    )
    assert resumed.status_code == 201
    resolved = client.post(
        f"/api/threads/{thread_id}/resolutions",
        json={
            "expected_state": "active",
            "basis_current_read_id": read["id"],
            "statement": "The cited Page is enough to resolve this bounded browser-path test.",
            "remaining_uncertainty": "This does not establish a broader product capability.",
            "stop_reason": "The M1 interaction is traceable to an exact existing Page.",
            "accepted_by": "browser-test",
        },
    )
    assert resolved.status_code == 201
    resolved_page = client.get(f"/threads/{thread_id}")
    assert "Accepted Resolution · revision 1" in resolved_page.text
    assert "Reopen this Thread" in resolved_page.text
    assert "State history" in resolved_page.text
    assert "Current Read history" in resolved_page.text
    assert "Resolution history" in resolved_page.text


def test_browser_finding_lineage_page_is_human_readable_and_linked_from_thread(database, tmp_path):
    context = seed_federal_register_control(database)
    client = _client(context, tmp_path)
    thread_id = _create_thread(client, context.case_id)
    read = _append_referenced_read(client, thread_id)
    resolution = client.post(
        f"/api/threads/{thread_id}/resolutions",
        json={
            "expected_state": "active",
            "basis_current_read_id": read["id"],
            "statement": "A bounded Resolution supplies this Finding lineage fixture.",
            "stop_reason": "The cited Page completes the fixture's narrow question.",
            "accepted_by": "browser-test",
        },
    ).json()["resolution"]
    contribution = client.post(
        f"/api/findings/{FEDERAL_REGISTER_FINDING_ID}/contributions",
        json={
            "thread_id": thread_id,
            "resolution_id": resolution["id"],
            "contribution_note": "The Thread supplies the exact browser-path Resolution.",
            "created_by": "browser-test",
        },
    )

    assert contribution.status_code == 201
    thread_page = client.get(f"/threads/{thread_id}")
    lineage_page = client.get(f"/findings/{FEDERAL_REGISTER_FINDING_ID}/lineage")

    assert f'href="/findings/{FEDERAL_REGISTER_FINDING_ID}/lineage"' in thread_page.text
    assert lineage_page.status_code == 200
    assert "Contributing Thread history" in lineage_page.text
    assert "Structured M1 lineage beside the canonical Finding Markdown" in lineage_page.text
    assert "The Thread supplies the exact browser-path Resolution." in lineage_page.text
    assert f'href="/threads/{thread_id}"' in lineage_page.text


def test_browser_interaction_script_keeps_forms_thin_clients_of_m1_routes():
    script = (Path(__file__).parents[1] / "src/sourcery/static/investigation.js").read_text()

    for action in (
        "thread-create",
        "section-create",
        "current-read",
        "state-change",
        "resolution",
        "reopen",
        "thread-organize",
        "relation-create",
        "finding-contribution",
    ):
        assert f'case "{action}"' in script
    assert "fetch(url" in script
    assert "Use either one Page ID or one Finding ID" in script
    assert "window.location.reload()" in script
