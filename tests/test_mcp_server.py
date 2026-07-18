from sourcery.mcp_server import mcp


def test_case_pulse_is_registered_as_a_librarian_read_tool():
    tools = mcp._tool_manager._tools

    assert "get_case_pulse" in tools
    assert "bounded feed, job, failure" in tools["get_case_pulse"].description
