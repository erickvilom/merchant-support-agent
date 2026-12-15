"""Tests the agent loop with a fake Claude client (no API key, no cost)."""
import json
from types import SimpleNamespace as NS

from src import agent, config, llm
from src.llm_anthropic import AnthropicProvider


class FakeMessages:
    """Turn 1: asks for search_docs. Turn 2: returns the final JSON answer."""

    def __init__(self, final_answer):
        self.calls = 0
        self.final_answer = final_answer

    def create(self, **kwargs):
        self.calls += 1
        usage = NS(input_tokens=100, output_tokens=20)
        if self.calls == 1:
            block = NS(type="tool_use", id="t1", name="search_docs", input={"query": "chargeback deadline"})
            return NS(stop_reason="tool_use", content=[block], usage=usage)
        return NS(stop_reason="end_turn", content=[NS(type="text", text=json.dumps(self.final_answer))], usage=usage)


def run_with(final_answer, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path)
    monkeypatch.setattr(llm, "_provider", AnthropicProvider(client=NS(beta=NS(messages=FakeMessages(final_answer)))))
    return agent.ask("How many days do I have to answer a chargeback?")


def test_grounded_answer(monkeypatch, tmp_path):
    r = run_with({"answered": True, "answer": "7 calendar days.", "sources": ["chargebacks"], "language": "en"}, monkeypatch, tmp_path)
    assert r["answered"] and r["sources"] == ["chargebacks"]
    assert r["tool_calls"][0]["tool"] == "search_docs"
    assert (tmp_path / "requests.jsonl").exists()


def test_invented_source_is_blocked(monkeypatch, tmp_path):
    r = run_with({"answered": True, "answer": "30 days.", "sources": ["made-up-doc"], "language": "en"}, monkeypatch, tmp_path)
    assert not r["answered"] and r["blocked_by_guardrail"]
