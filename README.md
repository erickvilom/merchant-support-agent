# Merchant Support Agent

🇬🇧 English · 🇲🇽 [Español](README.es.md)

A small, end-to-end **multi-agent** AI support assistant for card-payment merchants. A router agent sends each question to a specialist agent (disputes, settlements, terminals, onboarding and online payments). The specialists answer from documentation, look up settlement status and open support tickets. It is built to show the core pieces of a production AI system: **agent orchestration, RAG, tool use, an MCP server, guardrails, evaluation, observability and deployment (API + Docker)**.

> All documents and data in this repo are **fictional samples** written for this demo. They are not the policies, prices or data of any real company.

## What it does

- **Routes questions (multi-agent).** A router agent classifies each question. Out-of-scope questions are refused right away; the rest go to one of four specialists, each with its own documents and only the tools it needs.
- **Answers from documentation only (RAG).** 10 short support documents (5 in English, 5 in Spanish) are split into sections, embedded locally and stored in ChromaDB. Answers must cite the document they used.
- **Uses tools.** `search_docs`, `get_settlement_status` (mock data) and `create_support_ticket` (simulated).
- **Exposes the same tools over MCP.** Any MCP client (Claude Desktop, Claude Code, Cursor) can use them.
- **Says "I don't have that information"** when the answer is not in the docs, instead of guessing.
- **Measures itself.** A 15-question evaluation reports correct answers, correct refusals, router accuracy, latency, tokens and cost, and can compare multi-agent vs. single-agent.
- **Runs as a service.** FastAPI endpoints, a metrics dashboard and a Dockerfile.

## Architecture

```mermaid
flowchart LR
    U[Merchant question<br/>CLI or POST /ask] --> G1[Guardrail: redact card numbers, emails, phones]
    G1 --> R{Router agent}
    R -- out of scope --> X[Refusal]
    R --> D[Disputes agent]
    R --> S[Settlements agent]
    R --> T[Terminals agent]
    R --> O[Onboarding & online agent]
    D & S & T & O -- tool calls --> TL{Tools}
    TL --> SD[search_docs<br/>filtered to the agent's docs] --> C[(ChromaDB<br/>local embeddings)]
    TL --> ST[get_settlement_status] --> M[(mock settlements)]
    TL --> TK[create_support_ticket] --> F[(tickets.jsonl)]
    D & S & T & O --> G2[Guardrail: cited sources must come from search results]
    G2 --> A[JSON answer]
    A --> L[(logs/requests.jsonl)] --> DB[/metrics and /dashboard/]
    MC[Any MCP client] <--> MCP[MCP server] --> TL
```

| Piece | File | Notes |
|---|---|---|
| Orchestration | `src/orchestrator.py`, `src/router.py`, `src/specialists.py` | Router agent with structured output picks one of 5 routes. Each specialist = same agent loop with a narrower prompt, a subset of documents and a subset of tools. |
| Agent loop | `src/agent.py` | Tool-use loop with a limit of 5 rounds; the guardrails and tool permissions run here. Also usable as a single general agent. |
| AI provider layer | `src/llm.py`, `src/llm_anthropic.py`, `src/llm_gemini.py` | One small interface, two implementations: Claude (Anthropic SDK) and Gemini (google-genai SDK). Switch with `LLM_PROVIDER`. Each provider runs its own tool-use loop and returns a JSON answer; the Gemini one also retries on rate limits (HTTP 429). |
| Retrieval (RAG) | `src/retriever.py` | One chunk per `##` section. Chroma's default local embedding model (all-MiniLM-L6-v2, ONNX). Metadata filter limits each specialist to its documents. |
| Tools | `src/tools.py` | Plain Python functions plus JSON schemas (`strict: true`). Shared by the agents and the MCP server. |
| Guardrails | `src/guardrails.py`, `src/agent.py` | PII redaction (Luhn-checked card numbers, emails, phones) on input, output, logs and tickets. Grounding check: an answer citing a document that search did not return becomes a refusal. Each agent can only run the tools it owns. Input length limit on the API. |
| MCP server | `src/mcp_server.py` | Python `mcp` SDK v2 (`MCPServer`), stdio transport. `src/mcp_demo.py` is a client that calls it. |
| Evaluation | `eval/run_eval.py`, `eval/questions.json` | 11 answerable questions (EN/ES) and 4 that must be refused (out of scope, not in docs, personal data request, prompt injection). Each question also has its accepted route(s). Deterministic scoring, no LLM judge. |
| Observability | `src/observability.py` | One JSON line per request (route, latency, tokens, tools, refusals, guardrail blocks) and a summary: answer and refusal rates, p50/p95 latency, cost per request, traffic by route. |
| Deployment | `src/api.py`, `Dockerfile` | FastAPI: `POST /ask`, `GET /health`, `GET /metrics`, `GET /dashboard`. The image builds the vector index at build time and has a health check. |
| Tests | `tests/` | 23 tests that run with no API key: guardrails, tools, MCP server, agent loop, router and specialists, API and metrics, and both AI providers (fake clients). |

## How to run

Requires Python 3.10+ and an API key for **either** Google Gemini (a free key from [Google AI Studio](https://aistudio.google.com/apikey) works, with rate limits) **or** Anthropic Claude. The provider is chosen with `LLM_PROVIDER` in `.env`.

```bash
git clone https://github.com/erickvilom/merchant-support-agent.git
cd merchant-support-agent
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env   then paste your key in .env
```

```bash
python -m pytest -q                         # 23 tests, free
python -m src.retriever                     # build the vector index (first run downloads the ~80 MB embedding model)
python -m eval.run_eval --retrieval         # retrieval-only eval, free
python -m src.ask "How many days do I have to respond to a chargeback?"
python -m src.ask "¿Cuál es el estado de mi liquidación STL-1004?"
python -m eval.run_eval                     # multi-agent eval  -> eval/results_<provider>_multi.md
python -m eval.run_eval --single            # single-agent eval -> eval/results_<provider>_single.md
python -m src.mcp_demo                      # start the MCP server and call its tools
uvicorn src.api:app --reload                # API at http://localhost:8000/docs, dashboard at /dashboard
```

### Docker

```bash
docker build -t merchant-support-agent .
docker run --env-file .env -p 8000:8000 merchant-support-agent
```

### Use the MCP server from Claude Desktop

Add this to `claude_desktop_config.json` (use your own paths):

```json
{
  "mcpServers": {
    "merchant-support": {
      "command": "/full/path/to/merchant-support-agent/.venv/bin/python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/full/path/to/merchant-support-agent"
    }
  }
}
```

## Results

**Retrieval (free, no LLM):** the right document appears in the top 4 results for 8 of 9 document questions (89%). The miss is a Spanish question about a document written in English (see Limitations). The agents are instructed to search again in the other language when the first search finds nothing useful.

**Full evaluation (15 questions, Gemini `gemini-3.5-flash-lite`, two runs per mode, December 2026):**

| Mode | Run 1 | Run 2 | Router accuracy | Avg latency (run 1) | Input tokens (run 1) |
|---|---|---|---|---|---|
| Multi-agent (router + specialists) | 14/15 | 15/15 | 15/15 in both runs | 1.9 s | 20,837 |
| Single agent | 15/15 | 14/15 | n/a | 1.5 s | 25,971 |

Correct refusals were 4/4 in every run (out-of-scope question, request for a cardholder's personal data, prompt-injection attempt). One run costs about 0.01 USD (paid-tier price equivalent, approximate). The latest run of each mode is saved in [`eval/results_gemini_multi.md`](eval/results_gemini_multi.md) and [`eval/results_gemini_single.md`](eval/results_gemini_single.md).

**Reading the results.** Each mode missed exactly one question in one of its two runs, and the missed question was different every time, so with 15 questions **there is no measurable difference between multi-agent and single agent**. Run-to-run variation is larger than any gap between them. The only consistent difference is cost: the specialists see fewer documents, so the multi-agent mode used about 20% fewer input tokens, at the price of one extra router call (slightly higher latency).

**Error analysis of the three misses**
- *Multi-agent, run 1, "How much is the fee per chargeback?" (in Spanish):* a real error. The document says 250, the specialist answered 2.50, mixing it up with another line of the same document ("2.50 per online transaction"). The evaluation caught it.
- *Single agent, run 2, "Why is settlement STL-1003 on hold?" (in Spanish):* the answer was correct (1,200.00 held for an open chargeback) but the model misspelled the word "contracargo", so the automatic keyword check failed. This is a false negative of the grader, not a model error. Scores above are reported as measured, without adjusting the grader afterwards.
- *Retrieval-only check:* the right document is in the top 4 for 8 of 9 document questions (89%). The miss is the same Spanish question about the English fee document, which is why cross-language retrieval is listed below as a limitation.

## Design decisions

- **Router + specialists instead of one big agent:** each specialist sees fewer documents and fewer tools, so there is less room for wrong answers or wrong tool calls, and each piece can be tested and improved on its own. Out-of-scope questions stop at the router, which saves cost. The eval measures whether this actually beats the single agent.
- **Specialists share one agent loop:** a specialist is configuration (prompt, documents, tools), not new code. Adding a specialist means adding one entry to `src/specialists.py`.
- **Local embeddings and ChromaDB:** free, offline, and enough for a small document set.
- **Guardrails in code, not only in the prompt:** prompts can be ignored or manipulated; redaction, grounding checks and tool permissions in code always run.
- **Structured JSON outputs:** make routes, refusals and citations machine-checkable, which the evaluation and guardrails rely on.
- **Provider-agnostic design:** agents depend on a small interface (`src/llm.py`), not on one vendor's SDK. Swapping or adding a model provider touches one file. Results depend on the model, so every report states which provider and model produced it.
- **Deterministic evaluation:** keyword, source and route checks are cheap, repeatable and easy to explain. An LLM judge would be the next step for open-ended answers.

## Limitations and next steps

- The default embedding model is English-centric, so cross-language retrieval is weaker. Next step: a multilingual embedding model or hybrid search (keywords + vectors).
- A wrong route cannot be corrected yet. Next step: let a specialist hand the question back to the router or to another specialist.
- 10 documents and 15 questions are a demo, not a production benchmark. Results vary between runs, so conclusions need more questions and more repetitions.
- The grader checks keywords and cited sources, so it can mark a correct answer as wrong (typos, synonyms) or miss a wrong number. Next step: add an LLM judge or exact-value checks for numbers.
- Only the Gemini provider has been run end to end against the real API. The Claude provider is covered by unit tests with a fake client, but has not been run with a real key yet.
- Settlement and ticket data are mocks; a real version would call authenticated internal APIs with per-merchant access control.
- Logs are a local JSONL file; production would export traces to an observability platform (for example OpenTelemetry) and add alerts.

## License

MIT
