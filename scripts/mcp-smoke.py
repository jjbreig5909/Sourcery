import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


REQUIRED_TOOLS = {
    "list_cases",
    "create_case",
    "get_case_coverage",
    "search",
    "search_exact",
    "get_document",
    "get_page",
    "get_passage_context",
    "inspect_provenance",
    "corpus_stats",
    "create_finding",
    "create_entity",
    "create_corkboard",
    "pin_to_corkboard",
    "connect_cards",
    "pull_thread",
    "get_corkboard",
}


async def smoke():
    parameters = StdioServerParameters(
        command="python",
        args=["-m", "sourcery.mcp_server"],
        env=os.environ.copy(),
    )
    async with stdio_client(parameters) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            missing = REQUIRED_TOOLS - names
            if missing:
                raise RuntimeError(f"Missing Librarian tools: {sorted(missing)}")
            listed = await session.call_tool("list_cases", {"limit": 50})
            if listed.isError or not listed.content:
                raise RuntimeError("Librarian could not list the First Spell Case")
            cases = json.loads(listed.content[0].text)["cases"]
            case = next(
                (item for item in cases if item["slug"] == "federal-reserve-monetary-policy-reports-2016-2026"),
                None,
            )
            if case is None:
                raise RuntimeError("The First Spell Case is not present")
            coverage = await session.call_tool("get_case_coverage", {"case_id": case["id"]})
            search = await session.call_tool(
                "search",
                {"case_id": case["id"], "query": "transitory bottlenecks", "limit": 1},
            )
            if coverage.isError or search.isError:
                raise RuntimeError("A Librarian MCP tool returned an error")
            board_result = None
            corkboard_id = os.environ.get("SOURCERY_CORKBOARD_ID")
            if corkboard_id:
                board = await session.call_tool("get_corkboard", {"corkboard_id": corkboard_id})
                if board.isError:
                    raise RuntimeError("Librarian could not retrieve the requested Corkboard")
                board_payload = json.loads(board.content[0].text)["corkboard"]
                if board_payload["id"] != corkboard_id:
                    raise RuntimeError("Librarian returned the wrong Corkboard")
                if not board_payload["edges"] or any(edge["status"] != "hypothesis" for edge in board_payload["edges"]):
                    raise RuntimeError("Corkboard red strings are not explicitly hypothetical")
                if not board_payload["pulls"]:
                    raise RuntimeError("Corkboard has no Pull-the-Thread receipt")
                board_result = {
                    "id": board_payload["id"],
                    "cards": len(board_payload["cards"]),
                    "hypothesis_edges": len(board_payload["edges"]),
                    "pull_receipts": len(board_payload["pulls"]),
                }
            print(json.dumps({
                "tool_count": len(names),
                "required_tools_present": sorted(REQUIRED_TOOLS),
                "coverage_ok": bool(coverage.content),
                "search_ok": bool(search.content),
                "corkboard_result": board_result,
            }, indent=2))


if __name__ == "__main__":
    asyncio.run(smoke())
