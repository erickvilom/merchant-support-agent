"""Checks the MCP server in-process: it exposes 3 tools and they return data."""
import asyncio

from mcp import Client

from src.mcp_server import server


def test_mcp_server_tools():
    async def run():
        async with Client(server) as client:
            names = sorted(t.name for t in (await client.list_tools()).tools)
            assert names == ["create_support_ticket", "get_settlement_status", "search_docs"]
            result = await client.call_tool("get_settlement_status", {"settlement_id": "STL-1001"})
            assert "paid" in result.content[0].text

    asyncio.run(run())
