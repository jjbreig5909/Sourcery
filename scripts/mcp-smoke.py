import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


REQUIRED_TOOLS = {
    "list_cases",
    "create_case",
    "get_case_coverage",
    "get_case_pulse",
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
    "propose_edge_revision",
    "get_edge_review",
    "lookup_entities",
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
            pulse = await session.call_tool("get_case_pulse", {"case_id": case["id"]})
            search = await session.call_tool(
                "search",
                {"case_id": case["id"], "query": "transitory bottlenecks", "limit": 1},
            )
            if coverage.isError or pulse.isError or search.isError:
                raise RuntimeError("A Librarian MCP tool returned an error")
            entity_lookup = await session.call_tool(
                "lookup_entities",
                {"case_id": case["id"], "query": "transitory", "limit": 10},
            )
            if entity_lookup.isError:
                raise RuntimeError("Librarian could not look up curated Case Entities")
            board_result = None
            corkboard_id = os.environ.get("SOURCERY_CORKBOARD_ID")
            if corkboard_id:
                board = await session.call_tool("get_corkboard", {"corkboard_id": corkboard_id})
                if board.isError:
                    raise RuntimeError("Librarian could not retrieve the requested Corkboard")
                board_payload = json.loads(board.content[0].text)["corkboard"]
                if board_payload["id"] != corkboard_id:
                    raise RuntimeError("Librarian returned the wrong Corkboard")
                valid_pairs = {
                    ("hypothesis", "red_string"),
                    ("inferred", "dashed"),
                    ("evidenced", "solid"),
                    ("snipped", "snipped"),
                }
                if not board_payload["edges"] or any(
                    (edge["status"], edge["style"]) not in valid_pairs
                    for edge in board_payload["edges"]
                ):
                    raise RuntimeError("Corkboard returned an invalid edge state/style pair")
                if not board_payload["pulls"]:
                    raise RuntimeError("Corkboard has no Pull-the-Thread receipt")
                board_result = {
                    "id": board_payload["id"],
                    "cards": len(board_payload["cards"]),
                    "edges": len(board_payload["edges"]),
                    "pull_receipts": len(board_payload["pulls"]),
                }
            edge_id = os.environ.get("SOURCERY_EDGE_ID")
            if edge_id and corkboard_id:
                edge_review = await session.call_tool(
                    "get_edge_review",
                    {"corkboard_id": corkboard_id, "edge_id": edge_id},
                )
                if edge_review.isError:
                    raise RuntimeError("Librarian could not retrieve the requested edge review")
            print(json.dumps({
                "tool_count": len(names),
                "required_tools_present": sorted(REQUIRED_TOOLS),
                "coverage_ok": bool(coverage.content),
                "pulse_ok": bool(pulse.content),
                "search_ok": bool(search.content),
                "corkboard_result": board_result,
            }, indent=2))


if __name__ == "__main__":
    asyncio.run(smoke())
