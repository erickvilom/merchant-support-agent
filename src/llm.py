"""AI provider layer. The rest of the code (agent, router) talks to this small interface
and does not know if the model behind it is Claude or Gemini.

A provider offers two things:
  complete_json(system, user, schema)            one call that returns JSON (used by the router)
  run_tool_loop(system, user, tools, execute, schema, max_rounds)
                                                 the tool-use loop (used by the agents)

Choose the provider with the LLM_PROVIDER environment variable ("anthropic" or "gemini").
"""
import json
import re
from dataclasses import dataclass, field

from src import config


@dataclass
class LoopResult:
    answer: dict | None                 # parsed JSON answer, or None if the model could not produce one
    refused: bool = False               # the provider's safety system declined the request
    usage: dict = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})


def parse_json_loose(text: str) -> dict | None:
    """Parse a JSON object even if the model wrapped it in ```json fences or added text around it."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            value = json.loads(match.group())
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


_provider = None


def get_provider():
    global _provider
    if _provider is None:
        if config.PROVIDER == "gemini":
            from src.llm_gemini import GeminiProvider
            _provider = GeminiProvider()
        elif config.PROVIDER == "anthropic":
            from src.llm_anthropic import AnthropicProvider
            _provider = AnthropicProvider()
        else:
            raise ValueError(f"Unknown LLM_PROVIDER '{config.PROVIDER}'. Use 'anthropic' or 'gemini'.")
    return _provider
