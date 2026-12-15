"""Observability: one JSON line per request in logs/requests.jsonl, and a summary of the metrics.

  python -m src.observability   -> prints the metrics summary
"""
import json
from datetime import datetime, timezone

from src import config


def log_request(question: str, result: dict, mode: str) -> None:
    config.LOGS_DIR.mkdir(exist_ok=True)
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,                                   # "single" agent or "multi" agent
        "provider": config.PROVIDER,
        "model": config.MODEL,
        "route": result.get("route"),
        "question": question,
        "answered": result["answered"],
        "sources": result.get("sources", []),
        "tools": [c["tool"] for c in result.get("tool_calls", [])],
        "blocked_by_guardrail": result.get("blocked_by_guardrail", False),
        "latency_ms": result["latency_ms"],
        **result["usage"],
    }
    with open(config.LOGS_DIR / "requests.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_logs() -> list[dict]:
    path = config.LOGS_DIR / "requests.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def percentile(values: list[int], p: float) -> int:
    if not values:
        return 0
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p * (len(values) - 1))))]


def summary(records: list[dict] | None = None) -> dict:
    records = load_logs() if records is None else records
    n = len(records)
    if n == 0:
        return {"requests": 0}
    lat = [r["latency_ms"] for r in records]
    tin = sum(r.get("input_tokens", 0) for r in records)
    tout = sum(r.get("output_tokens", 0) for r in records)
    cost = tin / 1e6 * config.PRICE_PER_MTOK["input"] + tout / 1e6 * config.PRICE_PER_MTOK["output"]
    routes: dict[str, int] = {}
    tools: dict[str, int] = {}
    for r in records:
        if r.get("route"):
            routes[r["route"]] = routes.get(r["route"], 0) + 1
        for t in r.get("tools", []):
            tools[t] = tools.get(t, 0) + 1
    return {
        "requests": n,
        "answered_rate": round(sum(r["answered"] for r in records) / n, 3),
        "refusal_rate": round(sum(not r["answered"] for r in records) / n, 3),
        "guardrail_blocks": sum(r.get("blocked_by_guardrail", False) for r in records),
        "latency_p50_ms": percentile(lat, 0.5),
        "latency_p95_ms": percentile(lat, 0.95),
        "avg_tokens_per_request": round((tin + tout) / n),
        "est_cost_usd_total": round(cost, 4),
        "est_cost_usd_per_request": round(cost / n, 5),
        "requests_by_route": routes,
        "tool_calls": tools,
    }


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
