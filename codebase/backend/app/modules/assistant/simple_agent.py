"""Marketing AI as a simple LangGraph tool-calling agent: llm -> tools -> llm, until the model answers.

Same shape as exercises/LanGraph/05_ToolsAndIntegration/05_rag_agent_with_retriever_tool.py.
The queries are the existing read-only ones in tools.py. Unlike service.py, this has no refusal
filters, no check of the model's wording, no daily call limit and no audit or usage logging.

Needs: pip install langgraph langchain-openai
Run from codebase/backend:  python -m app.modules.assistant.simple_agent
"""
import json
from datetime import date
from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from app.core.config import settings
from app.core.security import Role
from app.core.trace import new_trace_id
from app.modules.assistant import tools as queries

SYSTEM_PROMPT = """
You answer marketing questions using the tools. You can only read; you cannot approve, launch, send or change anything.
Use only facts and numbers returned by the tools. If they do not answer the question, say so.
Never invent a date: pass one to a tool only if the question gives it.
Say whether the data is SIMULATED or LIVE_TEST. An email "accepted" by the provider is not "delivered" or "read".
Customer groups: Engaged regulars, Quiet-app regulars, Lapsed buyers, Newer light buyers, Browsers yet to buy.
Answer in at most 3 sentences. Today's date is {today}. The lab's experiment dates are in January 2026.
"""


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


def build_graph(role: Role):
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
                     temperature=0, timeout=30).bind_tools(agent_tools)

    def should_continue(state: AgentState) -> bool:
        return bool(state["messages"][-1].tool_calls)

    def call_llm(state: AgentState):
        system = SystemMessage(content=SYSTEM_PROMPT.format(today=date.today()))
        return {"messages": [llm.invoke([system] + list(state["messages"]))]}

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


def answer_question(question: str, user: dict) -> dict:
    """Returns the same shape as service.answer_question, so the web page can show it unchanged."""
    result = build_graph(user["role"]).invoke({"messages": [HumanMessage(content=question)]},
                                              {"recursion_limit": 10})
    # The page shows the records of one query: the last one the model made
    records = [m.content for m in result["messages"] if isinstance(m, ToolMessage) and m.content.startswith("{")]
    evidence = json.loads(records[-1]) if records else None
    return {"status": evidence["status"] if evidence else "OK", "reason": None,
            "answer": result["messages"][-1].content, "evidence": evidence, "worded_by_model": True,
            "trace_id": new_trace_id()}


if __name__ == "__main__":
    while True:
        asked = input("\nWhat is your question: ")
        if asked.lower() in ("exit", "quit"):
            break
        print(answer_question(asked, {"user_id": "analyst", "role": Role.ANALYST})["answer"])
