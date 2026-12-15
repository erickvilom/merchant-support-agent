"""Central settings. Change values here, not inside the other files."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
DATA_DIR = ROOT / "data"
CHROMA_DIR = ROOT / ".chroma"          # local vector database (not committed)
LOGS_DIR = ROOT / "logs"               # request logs for observability (not committed)

COLLECTION_NAME = "merchant_docs"
TOP_K = 4                              # how many chunks the search returns

# Which AI provider runs the agents: "anthropic" (Claude) or "gemini" (Google AI Studio).
PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").lower()
DEFAULT_MODELS = {"anthropic": "claude-opus-5-5", "gemini": "gemini-3.5-flash-lite"}
# Model can be overridden with LLM_MODEL (CLAUDE_MODEL still works for backwards compatibility).
MODEL = os.getenv("LLM_MODEL") or os.getenv("CLAUDE_MODEL") or DEFAULT_MODELS.get(PROVIDER, "")
EFFORT = os.getenv("CLAUDE_EFFORT", "low")   # Claude only. low is enough for short support answers
# Model for the router agent. It only classifies, so a cheaper model also works.
ROUTER_MODEL = os.getenv("ROUTER_MODEL", MODEL)
MAX_TOOL_ROUNDS = 5                    # safety limit for the agent loop

# Approximate USD price per million tokens, only used to estimate cost in reports.
# For Gemini the free tier costs 0; the number shown is the paid-tier equivalent.
PRICES = {
    "anthropic": {"input": 4.00, "output": 20.00},
    "gemini": {"input": 0.30, "output": 2.50},
}
PRICE_PER_MTOK = PRICES.get(PROVIDER, PRICES["anthropic"])
