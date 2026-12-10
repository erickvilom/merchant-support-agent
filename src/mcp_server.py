"""MCP server that exposes the same three tools to any MCP client
(Claude Desktop, Claude Code, Cursor, ...). Runs over stdio.

Start it with:  python -m src.mcp_server
"""
from mcp.server.mcpserver import MCPServer

from src import tools

server = MCPServer(
    name="merchant-support",
    instructions="Tools for card-payment merchant support. Data is fictional and for demo only.",
)


@server.tool()
def search_docs(query: str) -> dict:
    """Search the merchant support documentation (English and Spanish)."""
    return tools.search_docs(query)


@server.tool()
def get_settlement_status(settlement_id: str) -> dict:
    """Get the status of a settlement by ID, for example STL-1001 (mock data)."""
    return tools.get_settlement_status(settlement_id)


@server.tool()
def create_support_ticket(merchant_id: str, summary: str, priority: str = "medium") -> dict:
    """Create a simulated support ticket. Priority: low, medium or high. Card data is redacted."""
    return tools.create_support_ticket(merchant_id, summary, priority)


if __name__ == "__main__":
    server.run()
