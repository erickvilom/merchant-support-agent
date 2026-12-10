"""Multi-agent orchestration: router -> specialist.

  question -> router agent -> (out of scope? refuse right away)
                           -> specialist agent (own docs + own tools) -> guardrails -> answer
"""
import time

from src.agent import run_agent
from src.guardrails import REFUSAL_EN, REFUSAL_ES, redact_pii
from src.observability import log_request
from src.router import route
from src.specialists import OUT_OF_SCOPE, SPECIALISTS

SPANISH_HINTS = ("¿", "¡", "á", "é", "í", "ó", "ú", "ñ", " qué ", " cómo ", " cuánto", " mi ", " el ", " la ")


def guess_language(text: str) -> str:
    t = f" {text.lower()} "
    return "es" if any(h in t for h in SPANISH_HINTS) else "en"


def handle(question: str) -> dict:
    start = time.time()
    decision = route(question)

    if decision["route"] == OUT_OF_SCOPE:
        result = {
            "answered": False,
            "answer": REFUSAL_ES if guess_language(question) == "es" else REFUSAL_EN,
            "sources": [],
            "tool_calls": [],
            "usage": dict(decision["usage"]),
        }
    else:
        result = run_agent(question, specialist=SPECIALISTS[decision["route"]], log=False)
        result["usage"]["input_tokens"] += decision["usage"]["input_tokens"]
        result["usage"]["output_tokens"] += decision["usage"]["output_tokens"]

    result["route"] = decision["route"]
    result["route_reason"] = decision.get("reason", "")
    result["latency_ms"] = int((time.time() - start) * 1000)
    log_request(redact_pii(question), result, mode="multi")
    return result
