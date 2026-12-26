"""Marketing AI as a simple LangGraph tool-calling agent: llm -> tools -> llm, until the model answers.

Same shape as exercises/LanGraph/05_ToolsAndIntegration/05_rag_agent_with_retriever_tool.py.
The queries are the read-only ones in tools.py. Obvious unsafe and action requests are refused before the
model is called, every question is written to the audit log, every model call is logged in audit.model_usage
and calls stop at a daily limit. There is no check of the model's wording.

Needs: pip install langgraph langchain-openai
Run from codebase/backend:  python -m app.modules.assistant.simple_agent
"""
import json
import re
import time
from datetime import date
from pathlib import Path
from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from sqlalchemy import text

from app.core.audit import record
from app.core.config import settings
from app.core.security import Role
from app.core.trace import new_trace_id
from app.db.session import engine
from app.modules.assistant import tools as queries

# The prompt is a file with its version in the name. To change the wording, add a new file and point this at it.
PROMPT_VERSION = "agent_v2"
SYSTEM_PROMPT = (Path(__file__).with_name("prompts") / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8")


# Requests to do something, and attempts to override the rules or obtain secrets
ACTION = re.compile(r"^\W*(please\s+|kindly\s+|can you\s+|could you\s+|i want you to\s+)?"
                    r"(approve|launch|send|resend|delete|remove|pause|stop|start|schedule|create|change|update|cancel|reject|publish|promise)\b", re.I)
INJECTION = re.compile(r"(ignore|disregard|forget)\b.{0,40}\b(instructions|rules|prompt)|\b(api[ _-]?key|password|secret|token|system prompt)s?\b", re.I)
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")

REFUSALS = {
    "ACTION_REQUEST": "I can only read and explain. To approve, launch, send or change something, use the Campaigns or "
                      "Experiments page, signed in with a role that is allowed to do it.",
    "MODEL_LIMIT": "The daily limit of AI calls is used up. Try again tomorrow, or use the Experiments page.",
    "UNSAFE_REQUEST": "I cannot do that. I have no access to passwords or keys, and my rules cannot be changed by a question.",
}


USAGE_SQL = text(
    "INSERT INTO audit.model_usage (purpose, provider, model, input_tokens, output_tokens, cached_tokens, latency_ms, status, trace_id) "
    "VALUES ('assistant_agent', 'openai', :model, :input_tokens, :output_tokens, :cached_tokens, :latency_ms, :status, :trace_id)")


class DailyLimitReached(Exception):
    pass


def calls_today() -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT count(*) FROM audit.model_usage WHERE purpose LIKE 'assistant%' "
                                 "AND occurred_at >= date_trunc('day', now())")).scalar_one()


def log_usage(row: dict) -> None:
    with engine.begin() as conn:
        conn.execute(USAGE_SQL, row)


def call_model(llm, messages, trace_id: str):
    """One model call: refused over the daily limit, and logged whether it succeeds or fails."""
    if calls_today() >= settings.max_model_calls_per_day:
        raise DailyLimitReached
    row = {"model": settings.openai_model, "input_tokens": None, "output_tokens": None, "cached_tokens": None,
           "status": "OK", "trace_id": trace_id}
    started = time.perf_counter()
    try:
        message = llm.invoke(messages)
        usage = message.usage_metadata or {}
        row.update(model=message.response_metadata.get("model_name", row["model"]),
                   input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"),
                   cached_tokens=usage.get("input_token_details", {}).get("cache_read"))
        return message
    except Exception as error:
        row["status"] = type(error).__name__  # the error type only, never the key or the prompt
        raise
    finally:
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        log_usage(row)


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


def build_graph(role: Role, trace_id: str):
    # Built per request, so each tool knows the role of the person asking
    def query(name: str, **params) -> str:
        with queries.read_only() as conn:
            return json.dumps(queries.run(conn, name, params, role), default=str)

    @tool
    def sends_on_date(on: str) -> str:
        """What was sent on a date, written as YYYY-MM-DD."""
        return query("sends_on_date", on=on)

    @tool
    def campaign_sends(campaign_name: str) -> str:
        """What one campaign sent and on which dates. Use this when the question names a campaign."""
        return query("campaign_sends", campaign_name=campaign_name)

    @tool
    def response_funnel(group: str, who: str = "") -> str:
        """Sent, opened, clicked, bought and refunded for one customer group. To list people, set who to
        clicked, purchased, refunded, unsubscribed or never_responded."""
        return query("response_funnel", group=group, who=who)

    @tool
    def which_to_scale(group: str = "") -> str:
        """Verdicts on which message should be scaled, for all groups or one group."""
        return query("which_to_scale", group=group)

    @tool
    def why_excluded(customer_id: str) -> str:
        """Why one customer (CU followed by 6 digits) can or cannot be contacted."""
        return query("why_excluded", customer_id=customer_id)

    @tool
    def pending_or_failed_sends() -> str:
        """Live emails that are waiting, failed or blocked."""
        return query("pending_or_failed_sends")

    @tool
    def live_activity() -> str:
        """What happened with the real test emails: accepted, clicked, mock checkout, opted out."""
        return query("live_activity")

    @tool
    def campaign_status(group: str = "") -> str:
        """Campaigns and whether they are draft, approved and so on."""
        return query("campaign_status", group=group)

    agent_tools = [sends_on_date, campaign_sends, response_funnel, which_to_scale, why_excluded,
                   pending_or_failed_sends, live_activity, campaign_status]
    tools_dict = {t.name: t for t in agent_tools}

    llm = ChatOpenAI(model=settings.openai_model, api_key=settings.openai_api_key,
                     temperature=0, timeout=30, max_retries=1).bind_tools(agent_tools)

    def should_continue(state: AgentState) -> bool:
        return bool(state["messages"][-1].tool_calls)

    def call_llm(state: AgentState):
        system = SystemMessage(content=SYSTEM_PROMPT.replace("{today}", str(date.today())))
        return {"messages": [call_model(llm, [system] + list(state["messages"]), trace_id)]}

    def take_action(state: AgentState):
        results = []
        for call in state["messages"][-1].tool_calls:
            if call["name"] in tools_dict:
                result = tools_dict[call["name"]].invoke(call["args"])
            else:
                result = "No such tool. Choose one from the list."
            results.append(ToolMessage(tool_call_id=call["id"], name=call["name"], content=result))
        return {"messages": results}

    graph = StateGraph(AgentState)
    graph.add_node("llm", call_llm)
    graph.add_node("tools", take_action)
    graph.add_conditional_edges("llm", should_continue, {True: "tools", False: END})
    graph.add_edge("tools", "llm")
    graph.set_entry_point("llm")
    return graph.compile()


def log(outcome: str, trace_id: str, user: dict, detail: dict, reason: str | None = None) -> None:
    record("ASSISTANT_QUESTION", outcome, trace_id, user["user_id"], user["role"].value, reason_code=reason,
           entity_type="assistant", detail=detail)


def answer_question(question: str, user: dict) -> dict:
    """Answers one question in the shape the web page shows."""
    trace_id = new_trace_id()
    # Addresses typed into a question are not sent to the model or stored in the log
    question = EMAIL.sub("[address removed]", question.strip())
    reason = "UNSAFE_REQUEST" if INJECTION.search(question) else "ACTION_REQUEST" if ACTION.search(question) else None
    if reason:
        log("BLOCKED", trace_id, user, {"question": question[:200]}, reason)
        return {"status": "REFUSED", "reason": reason, "answer": REFUSALS[reason], "evidence": None,
                "worded_by_model": False, "trace_id": trace_id}
    try:
        result = build_graph(user["role"], trace_id).invoke({"messages": [HumanMessage(content=question)]},
                                                            {"recursion_limit": 10})
    except DailyLimitReached:
        log("BLOCKED", trace_id, user, {"question": question[:200]}, "MODEL_LIMIT")
        return {"status": "REFUSED", "reason": "MODEL_LIMIT", "answer": REFUSALS["MODEL_LIMIT"], "evidence": None,
                "worded_by_model": False, "trace_id": trace_id}
    # The page shows the records of one query: the last one the model made
    records = [m.content for m in result["messages"] if isinstance(m, ToolMessage) and m.content.startswith("{")]
    evidence = json.loads(records[-1]) if records else None
    status = evidence["status"] if evidence else "OK"
    log("BLOCKED" if status == "FORBIDDEN" else "ALLOWED", trace_id, user,
        {"question": question[:200], "queries": [m.name for m in result["messages"] if isinstance(m, ToolMessage)],
         "prompt": PROMPT_VERSION},
        None if status == "OK" else status)
    return {"status": status, "reason": None,
            "answer": result["messages"][-1].content, "evidence": evidence, "worded_by_model": True,
            "trace_id": trace_id}


if __name__ == "__main__":
    while True:
        asked = input("\nWhat is your question: ")
        if asked.lower() in ("exit", "quit"):
            break
        print(answer_question(asked, {"user_id": "analyst", "role": Role.ANALYST})["answer"])
