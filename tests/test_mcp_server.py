import inspect

import sourcery.mcp_server as server


mcp = server.mcp


def test_case_pulse_is_registered_as_a_librarian_read_tool():
    tools = mcp._tool_manager._tools

    assert "get_case_pulse" in tools
    assert "bounded feed, job, failure" in tools["get_case_pulse"].description


def test_reprocessing_is_the_only_bounded_ocr_write_tool():
    tools = mcp._tool_manager._tools
    request_reprocessing = getattr(server, "request_reprocessing", None)

    assert "request_reprocessing" in tools
    assert request_reprocessing is not None
    assert "generic job" not in tools["request_reprocessing"].description.lower()
    assert "enqueue" not in tools
    assert str(inspect.signature(request_reprocessing)) == "(page_id: str, reason: str, force: bool = False) -> dict"
    assert request_reprocessing.__doc__ == (
        "Request controlled OCR reprocessing for one Page; reason is required and force creates a new receipt."
    )
