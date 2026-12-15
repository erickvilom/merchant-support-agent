"""Gemini provider tests with a fake Google client (no API key, no network)."""
import json
from types import SimpleNamespace as NS

from src import config, llm, orchestrator
from src.llm import parse_json_loose
from src.llm_gemini import GeminiProvider, _strip_additional_properties

META = NS(prompt_token_count=40, response_token_count=8, thoughts_token_count=2)
ANSWER = {"answered": True, "answer": "7 calendar days.", "sources": ["chargebacks"], "language": "en"}


def response(text=None, calls=None):
    content = NS(role="model", parts=[])
    return NS(text=text, function_calls=calls or [], candidates=[NS(content=content)], usage_metadata=META, prompt_feedback=None)


class FakeModels:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def generate_content(self, model, contents, config):
        self.requests.append({"model": model, "contents": list(contents), "config": config})
        return self.replies.pop(0)


def provider(replies, monkeypatch, tmp_path):
    fake = FakeModels(replies)
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path)
    monkeypatch.setattr(llm, "_provider", GeminiProvider(client=NS(models=fake)))
    return fake


def test_parse_json_loose_handles_fences_and_extra_text():
    assert parse_json_loose('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_loose('Sure! {"a": 1} Hope it helps') == {"a": 1}
    assert parse_json_loose("no json here") is None


def test_schema_cleanup_removes_unsupported_keys():
    schema = {"type": "object", "additionalProperties": False, "properties": {"x": {"type": "string", "strict": True}}}
    assert _strip_additional_properties(schema) == {"type": "object", "properties": {"x": {"type": "string"}}}


def test_gemini_multi_agent_flow(monkeypatch, tmp_path):
    fake = provider([
        response(text=json.dumps({"route": "disputes", "reason": "chargeback"})),                  # router
        response(calls=[NS(name="search_docs", args={"query": "chargeback deadline"})]),          # specialist asks for a tool
        response(text="```json\n" + json.dumps(ANSWER) + "\n```"),                                # specialist answers
    ], monkeypatch, tmp_path)
    r = orchestrator.handle("How many days do I have to respond to a chargeback?")
    assert r["route"] == "disputes" and r["answered"] and r["sources"] == ["chargebacks"]
    assert [c["tool"] for c in r["tool_calls"]] == ["search_docs"]
    assert r["usage"]["input_tokens"] == 120          # 3 calls x 40
    # the tool result was sent back to the model as a function response
    last_contents = fake.requests[-1]["contents"]
    assert len(last_contents) == 3 and last_contents[-1].role == "user"


def test_gemini_repairs_invalid_json(monkeypatch, tmp_path):
    fake = provider([
        response(text="The deadline is 7 days."),             # not JSON
        response(text=json.dumps(ANSWER)),                      # repair call
    ], monkeypatch, tmp_path)
    result = llm.get_provider().run_tool_loop("sys", "question", [], lambda n, a: {}, {"type": "object"}, 3)
    assert result.answer == ANSWER
    assert fake.requests[1]["config"].response_mime_type == "application/json"


def test_gemini_blocked_prompt_is_a_refusal(monkeypatch, tmp_path):
    blocked = response(text=None)
    blocked.prompt_feedback = NS(block_reason="SAFETY")
    provider([blocked], monkeypatch, tmp_path)
    result = llm.get_provider().run_tool_loop("sys", "question", [], lambda n, a: {}, {"type": "object"}, 3)
    assert result.refused


def test_gemini_retries_on_rate_limit(monkeypatch, tmp_path):
    from google.genai import errors

    from src import llm_gemini

    monkeypatch.setattr(llm_gemini.time, "sleep", lambda s: None)
    fake = provider([response(text=json.dumps({"route": "fees", "reason": "x"}))], monkeypatch, tmp_path)
    original = fake.generate_content
    state = {"calls": 0}

    def flaky(**kwargs):
        state["calls"] += 1
        if state["calls"] == 1:
            raise errors.APIError(429, {"error": {"message": "quota"}})
        return original(**kwargs)

    fake.generate_content = flaky
    decision, usage, refused = llm.get_provider().complete_json("sys", "q", {"type": "object"})
    assert decision == {"route": "fees", "reason": "x"} and state["calls"] == 2
