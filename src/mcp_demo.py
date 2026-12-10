"""Small MCP client: starts the server as a subprocess (stdio), lists its tools and calls two.

  python -m src.mcp_demo
"""
import asyncio
import sys

from mcp import Client, StdioServerParameters

from src import config


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server"], cwd=str(config.ROOT))
    async with Client(params) as client:
        tools = await client.list_tools()
        print("Tools exposed by the server:", [t.name for t in tools.tools])

        result = await client.call_tool("get_settlement_status", {"settlement_id": "STL-1003"})
        print("\nget_settlement_status(STL-1003):", result.content[0].text)

        result = await client.call_tool("search_docs", {"query": "chargeback response deadline"})
        print("\nsearch_docs(...):", result.content[0].text[:300], "...")


if __name__ == "__main__":
    asyncio.run(main())
