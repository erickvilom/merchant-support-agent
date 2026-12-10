"""Web API so the agent can be deployed as a service.

  uvicorn src.api:app --reload      -> http://localhost:8000/docs (interactive API page)

Endpoints:
  POST /ask        {"question": "...", "mode": "multi" | "single"}
  GET  /health     liveness check for the server / container
  GET  /metrics    metrics summary from the request logs (JSON)
  GET  /dashboard  the same metrics as a simple HTML page
"""
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

load_dotenv()
from src.agent import ask  # noqa: E402
from src.observability import load_logs, summary  # noqa: E402
from src.orchestrator import handle  # noqa: E402

app = FastAPI(title="Merchant Support Agent", version="1.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)   # guardrail: bounded input size
    mode: Literal["multi", "single"] = "multi"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ask")
def ask_endpoint(req: AskRequest) -> dict:
    try:
        r = handle(req.question) if req.mode == "multi" else ask(req.question)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent error: {type(exc).__name__}: {str(exc)[:200]}") from exc
    return {k: r.get(k) for k in ("answered", "answer", "sources", "route", "tool_calls", "latency_ms", "usage")}


@app.get("/metrics")
def metrics() -> dict:
    return summary()


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> str:
    s = summary()
    recent = load_logs()[-15:][::-1]
    cards = "".join(
        f"<div class='card'><div class='label'>{k.replace('_', ' ')}</div><div class='value'>{v}</div></div>"
        for k, v in s.items() if not isinstance(v, dict)
    )
    rows = "".join(
        f"<tr><td>{r['time']}</td><td>{r.get('route') or '-'}</td><td>{r['question'][:70]}</td>"
        f"<td>{'yes' if r['answered'] else 'no'}</td><td>{r['latency_ms']}</td>"
        f"<td>{r.get('input_tokens', 0) + r.get('output_tokens', 0)}</td></tr>"
        for r in recent
    )
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Agent metrics</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#1f2937}}
.cards{{display:flex;flex-wrap:wrap;gap:.75rem}}.card{{border:1px solid #e5e7eb;border-radius:8px;padding:.75rem 1rem;min-width:150px}}
.label{{font-size:.75rem;color:#6b7280;text-transform:uppercase}}.value{{font-size:1.4rem;font-weight:600}}
table{{border-collapse:collapse;margin-top:1.5rem;width:100%}}td,th{{border-bottom:1px solid #e5e7eb;padding:.4rem;text-align:left;font-size:.9rem}}</style>
</head><body><h1>Merchant Support Agent: metrics</h1>
<div class="cards">{cards}</div>
<p>Requests by route: {s.get('requests_by_route', {})} &nbsp; Tool calls: {s.get('tool_calls', {})}</p>
<table><tr><th>Time (UTC)</th><th>Route</th><th>Question</th><th>Answered</th><th>Latency ms</th><th>Tokens</th></tr>{rows}</table>
</body></html>"""
