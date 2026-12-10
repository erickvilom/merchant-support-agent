"""Command line.
  python -m src.ask "your question"            -> multi-agent (router + specialist)
  python -m src.ask --single "your question"   -> single general agent
"""
import sys

from dotenv import load_dotenv

load_dotenv()
from src.agent import ask  # noqa: E402
from src.orchestrator import handle  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    single = "--single" in args
    question = " ".join(a for a in args if a != "--single") or input("Question: ")
    r = ask(question) if single else handle(question)
    print("\n" + r["answer"])
    if not single:
        print(f"\nroute={r['route']}  ({r['route_reason']})")
    print(f"answered={r['answered']}  sources={r['sources']}  tools={[c['tool'] for c in r['tool_calls']]}")
    print(f"latency={r['latency_ms']} ms  tokens in/out={r['usage']['input_tokens']}/{r['usage']['output_tokens']}")
