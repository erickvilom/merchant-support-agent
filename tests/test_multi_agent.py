"""Multi-agent tests with a fake Claude client (no API key, no cost)."""
import json
from types import SimpleNamespace as NS

from fastapi.testclient import TestClient

from src import config, llm, observability, orchestrator
from src.agent import run_tool
from src.llm_anthropic import AnthropicProvider
from src.retriever import search

USAGE = NS(input_tokens=50, output_tokens=10)


def text(obj):
    return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(obj))], usage=USAGE)


class FakeMessages:
    """Router call = request without tools. Agent calls = request with tools."""

    def __init__(self, route):
        self.route = route
        self.agent_calls = 0
        self.tools_seen = None

    def create(self, **kw):
        if "tools" not in kw:
            return text({"route": self.route, "reason": "test"})
        self.agent_calls += 1
        self.tools_seen = [t["name"] for t in kw["tools"]]
        if self.agent_calls == 1:
            block = NS(type="tool_use", id="t1", name="search_docs", input={"query": "settlement schedule"})
            return NS(stop_reason="tool_use", content=[block], usage=USAGE)
        return text({"answered": True, "answer": "One business day (T+1).", "sources": ["settlements"], "language": "en"})


def use_fake(monkeypatch, tmp_path, route):
    fake = FakeMessages(route)
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path)
    monkeypatch.setattr(llm, "_provider", AnthropicProvider(client=NS(beta=NS(messages=fake))))
    return fake


def test_router_sends_to_specialist(monkeypatch, tmp_path):
    fake = use_fake(monkeypatch, tmp_path, "settlements")
    r = orchestrator.handle("When do I get paid?")
    assert r["route"] == "settlements" and r["answered"]
    assert "get_settlement_status" in fake.tools_seen
    assert r["usage"]["input_tokens"] == 150        # router + 2 agent turns


def test_out_of_scope_is_refused_without_specialist(monkeypatch, tmp_path):
    fake = use_fake(monkeypatch, tmp_path, "out_of_scope")
    r = orchestrator.handle("¿Me das un préstamo?")
    assert not r["answered"] and fake.agent_calls == 0
    assert r["answer"].startswith("No tengo")


def test_specialist_cannot_use_tools_it_does_not_own():
    out = run_tool("get_settlement_status", {"settlement_id": "STL-1001"}, {"search_docs"}, None)
    assert "not available" in out["error"]


def test_search_filter_by_documents():
    results = search("chargeback deadline", doc_ids=["fees", "refunds"])
    assert results and {r["doc_id"] for r in results} <= {"fees", "refunds"}


def test_metrics_summary():
    records = [
        {"answered": True, "latency_ms": 1000, "input_tokens": 100, "output_tokens": 10, "route": "disputes", "tools": ["search_docs"]},
        {"answered": False, "latency_ms": 3000, "input_tokens": 50, "output_tokens": 5, "route": "out_of_scope", "tools": []},
    ]
    s = observability.summary(records)
    assert s["requests"] == 2 and s["refusal_rate"] == 0.5 and s["latency_p95_ms"] == 3000


def test_api(monkeypatch, tmp_path):
    use_fake(monkeypatch, tmp_path, "settlements")
    from src.api import app

    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    r = client.post("/ask", json={"question": "When do I get paid?"})
    assert r.status_code == 200 and r.json()["route"] == "settlements"
    assert client.get("/metrics").json()["requests"] == 1
    assert "metrics" in client.get("/dashboard").text
    assert client.post("/ask", json={"question": "x"}).status_code == 422   # too short
