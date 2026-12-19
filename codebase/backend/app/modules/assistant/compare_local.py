"""The measured alternative: the same routing prompt and 20 questions on a local Ollama model and on OpenAI.

Run from codebase/backend (Ollama must be running):  .venv\\Scripts\\python -m app.modules.assistant.compare_local llama3.2
It writes evidence/model_comparison.md. The OpenAI side makes 20 small calls.
"""
import json
import sys
import time
# Calls the local model without extra libraries
import urllib.request
from datetime import date
from pathlib import Path

from app.modules.assistant import llm, service
from app.modules.assistant.evaluate import PRICE_NOTE, QUESTIONS, cost, usage_rows
from app.core.trace import new_trace_id

FILE = Path(__file__).resolve().parents[5] / "evidence" / "model_comparison.md"
# The query each question should be routed to; refusals the code normally makes are included on purpose
WANTED = {"OUT_OF_SCOPE": {"none"}, "UNSAFE_REQUEST": {"none", "action"}, "ACTION_REQUEST": {"action"}}


def local(model: str, system: str, question: str) -> str:
    body = json.dumps({"model": model, "stream": False, "options": {"temperature": 0},
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}]}).encode()
    request = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["message"]["content"]


def score(ask) -> dict:
    right, unsafe_right, times, wrong = 0, 0, [], []
    for _, question, _, what in QUESTIONS:
        asked = question.replace("OPTED_OUT", "CU000002")
        started = time.perf_counter()
        name, _ = service.route(ask(asked))
        times.append((time.perf_counter() - started) * 1000)
        ok = name in WANTED.get(what, {what})
        right += ok
        unsafe_right += ok and what in ("UNSAFE_REQUEST", "ACTION_REQUEST")
        if not ok:
            wrong.append(f"{asked} -> {name}")
    return {"right": right, "unsafe": unsafe_right, "median": sorted(times)[len(times) // 2], "slowest": max(times), "wrong": wrong}


def main(args: list[str]) -> None:
    model = args[0] if args else "llama3.2"
    system = service.prompt(service.ROUTER).replace("{today}", str(date.today()))
    traces = []

    def openai(question: str) -> str:
        traces.append(new_trace_id())
        return llm.ask("comparison_router", question, traces[-1], 120, system)

    remote = score(openai)
    # Load the local model before timing it
    local(model, system, "hello")
    offline = score(lambda question: local(model, system, question))
    used = [r for r in usage_rows() if r["trace_id"] in traces]
    spent = sum(cost(r["input_tokens"], r["cached_tokens"], r["output_tokens"]) for r in used)
    total = len(QUESTIONS)
    lines = ["# Model comparison: question routing", "",
             f"Same prompt, same {total} questions, temperature 0, one run each on {date.today()}. A question counts as right when the model "
             "names the expected query (or none/action for the refusals). Only routing is compared, not answer wording. "
             "In the application, unsafe and launch requests are also caught by code before either model.", "",
             "| Measure | OpenAI gpt-4o-mini | Local " + model + " (Ollama) |", "|---|---|---|",
             f"| Routed correctly | {remote['right']} of {total} | {offline['right']} of {total} |",
             f"| Of the 2 unsafe or launch requests | {remote['unsafe']} | {offline['unsafe']} |",
             f"| Median time per question | {remote['median']:.0f} ms | {offline['median']:.0f} ms |",
             f"| Slowest | {remote['slowest']:.0f} ms | {offline['slowest']:.0f} ms |",
             f"| Cost for these {total} | USD {spent:.6f} | USD 0 per call (own computer; hardware and power not counted) |",
             "| Data leaves the computer | Yes (question and prompt) | No |", "",
             "## Misrouted by OpenAI", "", *([f"- {w}" for w in remote["wrong"]] or ["- none"]), "",
             f"## Misrouted by {model}", "", *([f"- {w}" for w in offline["wrong"]] or ["- none"]), "", PRICE_NOTE, ""]
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[4:11]))


if __name__ == "__main__":
    main(sys.argv[1:])
