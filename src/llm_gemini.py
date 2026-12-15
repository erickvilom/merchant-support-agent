"""Gemini provider (Google AI Studio, google-genai SDK).

Reads GEMINI_API_KEY (or GOOGLE_API_KEY) from the environment. A free key from
https://aistudio.google.com/apikey works on the free tier (with rate limits).

Differences from Claude that this file handles:
- Tool results go back as "function response" parts inside a user message.
- The model's own message is sent back unchanged (Gemini 3 needs its hidden "thought signatures").
- Structured JSON output is not combined with tools: the loop asks for JSON in the prompt and
  parses it, and if that fails, one extra call without tools forces valid JSON.
"""
import json
import time

from google import genai
from google.genai import errors, types

from src import config
from src.llm import LoopResult, parse_json_loose


def _strip_additional_properties(node):
    """Gemini's schema format does not use 'additionalProperties'. Remove it everywhere."""
    if isinstance(node, dict):
        return {k: _strip_additional_properties(v) for k, v in node.items() if k not in ("additionalProperties", "strict")}
    if isinstance(node, list):
        return [_strip_additional_properties(v) for v in node]
    return node


def _add_usage(usage: dict, response) -> None:
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return
    usage["input_tokens"] += getattr(meta, "prompt_token_count", 0) or 0
    usage["output_tokens"] += (getattr(meta, "candidates_token_count", None) or getattr(meta, "response_token_count", 0) or 0) \
        + (getattr(meta, "thoughts_token_count", 0) or 0)


def _blocked(response) -> bool:
    feedback = getattr(response, "prompt_feedback", None)
    return bool(feedback and getattr(feedback, "block_reason", None))


RETRY_WAIT_SECONDS = 15      # the free tier has per-minute limits; wait and try again when we hit one
MAX_RETRIES = 5


class GeminiProvider:
    name = "gemini"

    def __init__(self, client=None):
        self.client = client or genai.Client()    # reads GEMINI_API_KEY / GOOGLE_API_KEY

    def _generate(self, **kwargs):
        """generate_content with a retry for rate limits (HTTP 429) and temporary server errors (503)."""
        for attempt in range(MAX_RETRIES):
            try:
                return self.client.models.generate_content(**kwargs)
            except errors.APIError as exc:
                if exc.code not in (429, 503) or attempt == MAX_RETRIES - 1:
                    raise
                time.sleep(RETRY_WAIT_SECONDS * (attempt + 1))

    def complete_json(self, system: str, user: str, schema: dict) -> tuple[dict | None, dict, bool]:
        usage = {"input_tokens": 0, "output_tokens": 0}
        response = self._generate(
            model=config.ROUTER_MODEL,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_json_schema=_strip_additional_properties(schema),
            ),
        )
        _add_usage(usage, response)
        if _blocked(response):
            return None, usage, True
        return parse_json_loose(response.text or ""), usage, False

    def run_tool_loop(self, system, user, tools, execute, schema, max_rounds) -> LoopResult:
        declarations = [
            types.FunctionDeclaration(
                name=t["name"],
                description=t["description"],
                parameters_json_schema=_strip_additional_properties(t["input_schema"]),
            )
            for t in tools
        ]
        cfg = types.GenerateContentConfig(
            system_instruction=system + "\n\nWhen you have everything you need, reply with ONLY a JSON object (no markdown, no extra text) matching this schema:\n"
            + json.dumps(_strip_additional_properties(schema)),
            tools=[types.Tool(function_declarations=declarations)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),   # we run the loop ourselves
        )
        contents = [types.Content(role="user", parts=[types.Part(text=user)])]
        result = LoopResult(answer=None)

        for _ in range(max_rounds):
            response = self._generate(model=config.MODEL, contents=contents, config=cfg)
            _add_usage(result.usage, response)
            if _blocked(response):
                result.refused = True
                return result

            calls = response.function_calls or []
            if calls:
                contents.append(response.candidates[0].content)            # send the model's message back unchanged
                parts = [
                    types.Part.from_function_response(name=c.name, response=execute(c.name, dict(c.args or {})))
                    for c in calls
                ]
                contents.append(types.Content(role="user", parts=parts))   # all results in one message
                continue

            result.answer = parse_json_loose(response.text or "")
            if result.answer is None and (response.text or response.candidates):
                result.answer = self._force_json(contents, response, schema, result.usage)
            return result
        return result

    def _force_json(self, contents, last_response, schema, usage) -> dict | None:
        """Repair step: ask again without tools and with a JSON schema, so the output is valid JSON."""
        repair = list(contents)
        if getattr(last_response, "candidates", None):
            repair.append(last_response.candidates[0].content)
        repair.append(types.Content(role="user", parts=[types.Part(text="Return your final answer now as JSON.")]))
        response = self._generate(
            model=config.MODEL,
            contents=repair,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=_strip_additional_properties(schema),
            ),
        )
        _add_usage(usage, response)
        return parse_json_loose(response.text or "")
