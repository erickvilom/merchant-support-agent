"""The three tools. Plain Python functions, shared by the Claude agent and the MCP server."""
import json
import uuid
from datetime import datetime, timezone

from src import config
from src.guardrails import redact_pii
from src.retriever import search


def search_docs(query: str, doc_ids: list[str] | None = None) -> dict:
    """Search the merchant support documentation (optionally only some documents)."""
    return {"results": search(query, doc_ids=doc_ids)}


def get_settlement_status(settlement_id: str) -> dict:
    """Look up a settlement in the mock data file (no real system is called)."""
    data = json.loads((config.DATA_DIR / "settlements.json").read_text(encoding="utf-8"))
    item = data.get(settlement_id.strip().upper())
    if item is None:
        return {"error": f"Settlement {settlement_id} not found."}
    return {"settlement_id": settlement_id.strip().upper(), **item}


def create_support_ticket(merchant_id: str, summary: str, priority: str = "medium") -> dict:
    """Create a simulated ticket. It is only appended to a local file."""
    if priority not in {"low", "medium", "high"}:
        priority = "medium"
    ticket = {
        "ticket_id": "TCK-" + uuid.uuid4().hex[:6].upper(),
        "merchant_id": merchant_id,
        "summary": redact_pii(summary),        # guardrail: never store card data
        "priority": priority,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "open",
    }
    config.DATA_DIR.mkdir(exist_ok=True)
    with open(config.DATA_DIR / "tickets.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ticket, ensure_ascii=False) + "\n")
    return ticket


# JSON schemas that describe the tools to Claude.
TOOL_SCHEMAS = [
    {
        "name": "search_docs",
        "description": "Search the merchant support documentation (terminals, chargebacks, settlements, refunds, fees, security, onboarding, online payments, batch close, support). Documents are in English and Spanish.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Search query."}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_settlement_status",
        "description": "Get the status of a settlement by its ID, for example STL-1001.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {"settlement_id": {"type": "string"}},
            "required": ["settlement_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "create_support_ticket",
        "description": "Create a support ticket when the merchant explicitly asks for one or the docs say to open a ticket and the merchant agrees.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "merchant_id": {"type": "string"},
                "summary": {"type": "string"},
                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["merchant_id", "summary", "priority"],
            "additionalProperties": False,
        },
    },
]

TOOL_FUNCTIONS = {
    "search_docs": search_docs,
    "get_settlement_status": get_settlement_status,
    "create_support_ticket": create_support_ticket,
}
