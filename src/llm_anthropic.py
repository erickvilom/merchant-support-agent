"""Claude provider (Anthropic SDK). Reads ANTHROPIC_API_KEY from the environment."""
import json

import anthropic

from src import config
from src.llm import LoopResult, parse_json_loose

BETAS = ["server-side-fallback-2026-07-01"]   # if the model declines, the API retries on a fallback model


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, client=None):
        self.client = client or anthropic.Anthropic()

    def _create(self, model: str, system: str, messages: list, schema: dict, tools: list | None = None):
        kwargs = {"tools": tools} if tools else {}
        return self.client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=system,
            messages=messages,
            output_config={"effort": config.EFFORT, "format": {"type": "json_schema", "schema": schema}},
            betas=BETAS,
            fallbacks="default",
            **kwargs,
        )

    def complete_json(self, system: str, user: str, schema: dict) -> tuple[dict | None, dict, bool]:
        """Returns (parsed JSON, usage, refused)."""
        response = self._create(config.ROUTER_MODEL, system, [{"role": "user", "content": user}], schema)
        usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
        if response.stop_reason == "refusal":
            return None, usage, True
        text = next((b.text for b in response.content if b.type == "text"), "")
        return parse_json_loose(text), usage, False

    def run_tool_loop(self, system, user, tools, execute, schema, max_rounds) -> LoopResult:
        messages = [{"role": "user", "content": user}]
        result = LoopResult(answer=None)
        for _ in range(max_rounds):
            response = self._create(config.MODEL, system, messages, schema, tools=tools)
            result.usage["input_tokens"] += response.usage.input_tokens
            result.usage["output_tokens"] += response.usage.output_tokens

            if response.stop_reason == "refusal":
                result.refused = True
                return result

            if response.stop_reason == "tool_use":
                messages.append({"role": "assistant", "content": response.content})
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        output = execute(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(output, ensure_ascii=False),
                        })
                messages.append({"role": "user", "content": tool_results})   # all results in one message
                continue

            text = next((b.text for b in response.content if b.type == "text"), "")
            result.answer = parse_json_loose(text)
            return result
        return result
