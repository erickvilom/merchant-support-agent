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

# Claude model. Can be overridden with the CLAUDE_MODEL environment variable.
MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("CLAUDE_EFFORT", "low")   # low is enough for short support answers
# Model for the router agent. It only classifies, so a cheaper model (e.g. claude-haiku-5-5) also works.
ROUTER_MODEL = os.getenv("ROUTER_MODEL", MODEL)
MAX_TOOL_ROUNDS = 5                    # safety limit for the agent loop

# Approximate USD price per million tokens, only used to estimate cost in the eval report.
PRICE_PER_MTOK = {"input": 4.00, "output": 20.00}
