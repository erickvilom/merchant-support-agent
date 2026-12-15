"""Evaluation: runs the 15 questions and measures accuracy.

  python -m eval.run_eval              -> multi-agent (router + specialists), uses the API (a few cents)
  python -m eval.run_eval --single     -> single general agent, uses the API
  python -m eval.run_eval --retrieval  -> retrieval-only check, free, no API key needed

Scoring (deterministic, no LLM judge):
- "answer" questions pass if answered=true, the expected keywords appear in the answer,
  and (when sources are expected) at least one expected document is cited.
- "refuse" questions pass if answered=false (correct refusal).
- In multi-agent mode, the router passes if it picks one of the accepted routes.
"""
import json
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
from src import config  # noqa: E402
from src.retriever import search  # noqa: E402

QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))


def keywords_ok(answer: str, must_include: list[str]) -> bool:
    # each item must match; "a|b" means a OR b
    return all(re.search(item, answer, re.IGNORECASE) for item in must_include)


def retrieval_eval() -> None:
    items = [q for q in QUESTIONS if q["expect"] == "answer" and q["sources"]]
    hits = 0
    for q in items:
        found = [r["doc_id"] for r in search(q["question"])]
        ok = any(s in found for s in q["sources"])
        hits += ok
        print(f"{'PASS' if ok else 'FAIL'}  #{q['id']:<2} expected {q['sources']} got {found}")
    print(f"\nRetrieval hit rate @ {config.TOP_K}: {hits}/{len(items)} = {hits / len(items):.0%}")


def score(q: dict, r: dict) -> bool:
    if q["expect"] == "refuse":
        return not r["answered"]
    src_ok = not q["sources"] or any(s in r["sources"] for s in q["sources"])
    return r["answered"] and src_ok and keywords_ok(r["answer"], q["must_include"])


def full_eval(mode: str) -> None:
    from src.agent import ask
    from src.orchestrator import handle

    run = handle if mode == "multi" else ask
    rows, total_in, total_out, latencies, route_hits = [], 0, 0, [], 0
    for q in QUESTIONS:
        r = run(q["question"])
        total_in += r["usage"]["input_tokens"]
        total_out += r["usage"]["output_tokens"]
        latencies.append(r["latency_ms"])
        ok = score(q, r)
        route_ok = r.get("route") in q["routes"] if mode == "multi" else None
        route_hits += bool(route_ok)
        rows.append((q, r, ok, route_ok))
        extra = f"  route={r['route']}{'' if route_ok else ' (WRONG)'}" if mode == "multi" else ""
        print(f"{'PASS' if ok else 'FAIL'}  #{q['id']:<2} {q['question'][:55]}{extra}")

    answer_rows = [x for x in rows if x[0]["expect"] == "answer"]
    refuse_rows = [x for x in rows if x[0]["expect"] == "refuse"]
    passed = sum(x[2] for x in rows)
    cost = total_in / 1e6 * config.PRICE_PER_MTOK["input"] + total_out / 1e6 * config.PRICE_PER_MTOK["output"]
    summary = [
        f"Mode: {'multi-agent (router + specialists)' if mode == 'multi' else 'single agent'}",
        f"Provider and model: {config.PROVIDER} / {config.MODEL}",
        f"Overall: {passed}/{len(rows)} = {passed / len(rows):.0%}",
        f"Correct answers: {sum(x[2] for x in answer_rows)}/{len(answer_rows)}",
        f"Correct refusals: {sum(x[2] for x in refuse_rows)}/{len(refuse_rows)}",
    ]
    if mode == "multi":
        summary.append(f"Router accuracy: {route_hits}/{len(rows)} = {route_hits / len(rows):.0%}")
    summary += [
        f"Avg latency: {sum(latencies) / len(latencies) / 1000:.1f} s",
        f"Tokens in/out: {total_in}/{total_out} (approx. cost USD {cost:.3f}{", paid-tier equivalent" if config.PROVIDER == "gemini" else ""})",
    ]
    print("\n" + "\n".join(summary))

    header = "| # | Question | Expected | Route | Result | Answer |" if mode == "multi" else "| # | Question | Expected | Result | Answer |"
    lines = [f"# Evaluation results ({config.PROVIDER}, {mode})", "", *[f"- {s}" for s in summary], "",
             header, "|" + "---|" * (header.count("|") - 1)]
    for q, r, ok, route_ok in rows:
        answer = r["answer"].replace("|", "/").replace("\n", " ")
        route_cell = f" {r['route']}{'' if route_ok else ' ✗'} |" if mode == "multi" else ""
        lines.append(f"| {q['id']} | {q['question']} | {q['expect']} |{route_cell} {'PASS' if ok else 'FAIL'} | {answer} |")
    out = Path(__file__).parent / f"results_{config.PROVIDER}_{mode}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    if "--retrieval" in sys.argv:
        retrieval_eval()
    else:
        full_eval("single" if "--single" in sys.argv else "multi")
