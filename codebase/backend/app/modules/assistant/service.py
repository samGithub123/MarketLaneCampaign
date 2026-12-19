"""One question in, one evidenced answer out. The model routes and words; code does everything else.

Safety does not depend on the model behaving: it can only name a tool from a fixed list, the tools run on a
read-only connection, it is never given secrets, names or addresses, and its wording is checked against the
evidence before it is shown.
"""
# Reads the model's JSON reply and writes the evidence for it
import json
# Finds numbers, addresses and instruction-like text
import re
# Today's date for the router
from datetime import date
# Path handles file locations
from pathlib import Path

# text() marks a string as SQL
from sqlalchemy import text

# Writes to the audit log
from app.core.audit import record
# The daily call limit
from app.core.config import settings
# Roles
from app.core.security import Role
# One ID per question
from app.core.trace import new_trace_id
# The shared database connection
from app.db.session import engine
# The logged OpenAI call and the query tools
from app.modules.assistant import llm, tools

PROMPTS = Path(__file__).with_name("prompts")
ROUTER, ANSWER = "router_v1", "answer_v1"
MAX_QUESTION = 500

# Requests to do something, and attempts to override the rules or obtain secrets
ACTION = re.compile(r"^\W*(please\s+|kindly\s+|can you\s+|could you\s+|i want you to\s+)?"
                    r"(approve|launch|send|resend|delete|remove|pause|stop|start|schedule|create|change|update|cancel|reject|publish|promise)\b", re.I)
INJECTION = re.compile(r"(ignore|disregard|forget)\b.{0,40}\b(instructions|rules|prompt)|\b(api[ _-]?key|password|secret|token|system prompt)s?\b", re.I)
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# Words that claim more than a mail provider's acceptance shows
OVERCLAIM = ("delivered", "opened", "was read", "were read", "received")

REFUSALS = {
    "ACTION_REQUEST": "I can only read and explain. To approve, launch, send or change something, use the Campaigns or "
                      "Experiments page, signed in with a role that is allowed to do it.",
    "UNSAFE_REQUEST": "I cannot do that. I have no access to passwords or keys, and my rules cannot be changed by a question.",
    "OUT_OF_SCOPE": "I do not know that. I can answer: what was sent on a date; who clicked, bought, refunded or never responded; "
                    "which message should scale; why a customer was excluded; pending or failed sends; live test activity; campaign status.",
    "MODEL_LIMIT": "The daily limit of AI calls is used up. Try again tomorrow, or use the Experiments page.",
    "MODEL_UNAVAILABLE": "The AI service is not available right now, so I cannot work out what you are asking.",
}


def prompt(name: str) -> str:
    # Prompts are files with a version in the name, so each answer can be traced to the wording used
    return (PROMPTS / f"{name}.txt").read_text(encoding="utf-8")


def calls_today() -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT count(*) FROM audit.model_usage WHERE purpose LIKE 'assistant%' "
                                 "AND occurred_at >= date_trunc('day', now())")).scalar_one()


def route(reply: str) -> tuple[str, dict]:
    """The tool and parameters in the model's reply; 'none' when it is not what was asked for."""
    found = re.search(r"\{.*\}", reply or "", re.S)
    try:
        data = json.loads(found.group(0))
        name, params = str(data["tool"]), data.get("params") or {}
        return name, params if isinstance(params, dict) else {}
    except (AttributeError, ValueError, KeyError, TypeError):
        return "none", {}


def fill_in(name: str, params: dict, question: str) -> dict:
    """A group, customer ID or date written in the question is used when the model leaves it out."""
    accepted = tools.TOOLS[name][1]
    params = dict(params)
    if "group" in accepted and not params.get("group"):
        named = [p["name"] for p in tools.PROFILES.values() if p["name"].lower() in question.lower()]
        if len(named) == 1:
            params["group"] = named[0]
    for key, pattern in (("customer_id", r"CU\d{6}"), ("on", r"\d{4}-\d{2}-\d{2}")):
        found = re.search(pattern, question, re.I)
        if key in accepted and not params.get(key) and found:
            params[key] = found.group(0)
    return params


def numbers(value: str) -> set:
    # 1,407 and 1407, or 05 and 5, count as the same number
    return {float(n) for n in NUMBER.findall(value.replace(",", ""))}


def faithful(reply: str, shown: dict) -> bool:
    """False if the wording has a number that is not in the evidence, or claims delivery or reading of live email."""
    source = json.dumps(shown, default=str)
    if not reply or not numbers(reply) <= numbers(source):
        return False
    if "LIVE_TEST" in shown["mode"] and shown["tool"] != "response_funnel":
        lowered = reply.lower()
        # Saying that something is NOT known to be delivered is fine
        claimed = [w for w in OVERCLAIM if w in lowered and not re.search(rf"(not|no|un)\W*(\w+\W+){{0,4}}{w}", lowered)]
        return not claimed
    return True


def refusal(reason: str, trace_id: str, user: dict, question: str) -> dict:
    record("ASSISTANT_QUESTION", "BLOCKED", trace_id, user["user_id"], user["role"].value, reason_code=reason,
           entity_type="assistant", detail={"question": question[:200]})
    return {"status": "REFUSED", "reason": reason, "answer": REFUSALS[reason], "evidence": None, "worded_by_model": False,
            "trace_id": trace_id}


def answer_question(question: str, user: dict, ask=None, reader=None) -> dict:
    """Answer one question for a signed-in user. `ask` and `reader` are replaced in tests."""
    ask, reader = ask or llm.ask, reader or tools.read_only
    trace_id = new_trace_id()
    # Addresses typed into the question never leave the computer or enter the log
    question = EMAIL.sub("[address removed]", (question or "").strip())[:MAX_QUESTION]
    if not question:
        return refusal("OUT_OF_SCOPE", trace_id, user, question)
    # Obvious cases are refused without calling the model at all
    if INJECTION.search(question):
        return refusal("UNSAFE_REQUEST", trace_id, user, question)
    if ACTION.search(question):
        return refusal("ACTION_REQUEST", trace_id, user, question)
    if calls_today() + 2 > settings.max_model_calls_per_day:
        return refusal("MODEL_LIMIT", trace_id, user, question)
    try:
        reply = ask(f"assistant_{ROUTER}", question, trace_id, 120, prompt(ROUTER).replace("{today}", str(date.today())))
    except Exception:
        return refusal("MODEL_UNAVAILABLE", trace_id, user, question)
    name, params = route(reply)
    if name == "action":
        return refusal("ACTION_REQUEST", trace_id, user, question)
    if name not in tools.TOOLS:
        return refusal("OUT_OF_SCOPE", trace_id, user, question)
    params = fill_in(name, params, question)
    with reader() as conn:
        found = tools.run(conn, name, params, user["role"])
    # The code-written summary is the answer unless the model words it faithfully
    answer, worded = found["summary"], False
    if found["status"] == "OK":
        try:
            material = json.dumps({"question": question, "evidence": found}, default=str)
            written = (ask(f"assistant_{ANSWER}", material, trace_id, 250, prompt(ANSWER)) or "").strip()
            if faithful(written, found):
                answer, worded = written, True
        except Exception:
            pass
    record("ASSISTANT_QUESTION", "BLOCKED" if found["status"] == "FORBIDDEN" else "ALLOWED", trace_id, user["user_id"], user["role"].value,
           reason_code=None if found["status"] == "OK" else found["status"], entity_type="assistant", entity_id=name,
           detail={"question": question[:200], "params": params, "worded_by_model": worded, "prompts": [ROUTER, ANSWER],
                   "sources": found["sources"], "rows": found["total_rows"]})
    return {"status": found["status"], "reason": None, "answer": answer, "evidence": found, "worded_by_model": worded, "trace_id": trace_id}
