"""
LangGraph Agent Orchestrator.
"""

from typing import TypedDict, Optional

from langgraph.graph import StateGraph

from app.llm.openai_client import ask_llm
from app.validation.query_validator import validate_query
from app.tools.account_tool import (
    get_account_balance,
    get_recent_transactions,
    get_credit_limit,
    block_debit_card,
    order_checkbook,
    get_fd_interest_rate
)
from app.core.logger import logger


class AgentState(TypedDict):

    query: str
    intent: Optional[str]
    tool_result: Optional[str]
    response: Optional[str]
    history: Optional[list]


async def validation_node(state: AgentState):

    validate_query(state["query"])

    return state


async def intent_node(state: AgentState):

    query = state["query"]
    query_lower = query.lower()
    if "balance" in query_lower:
        return {"intent": "balance"}
    elif "transaction" in query_lower or "statement" in query_lower or "recent" in query_lower:
        return {"intent": "transactions"}
    elif "limit" in query_lower or "credit" in query_lower:
        return {"intent": "credit_limit"}
    elif "block" in query_lower or "stolen" in query_lower or "lost" in query_lower:
        return {"intent": "block_card"}
    elif "checkbook" in query_lower or "check book" in query_lower or "cheque" in query_lower:
        return {"intent": "order_checkbook"}
    elif "interest" in query_lower or "rate" in query_lower or "fixed deposit" in query_lower or "fd" in query_lower.split():
        return {"intent": "fd_interest"}

    return {"intent": "general"}


async def tool_node(state: AgentState):

    intent = state.get("intent")
    
    if intent == "balance":
        result = await get_account_balance("12345")
        return {"tool_result": result["balance"]}
    elif intent == "transactions":
        result = await get_recent_transactions("12345")
        return {"tool_result": str(result["transactions"])}
    elif intent == "credit_limit":
        result = await get_credit_limit("12345")
        return {"tool_result": f"Limit: {result['credit_limit']}, Available: {result['available_credit']}"}
    elif intent == "block_card":
        result = await block_debit_card("12345")
        return {"tool_result": result["message"]}
    elif intent == "order_checkbook":
        result = await order_checkbook("12345")
        return {"tool_result": result["message"]}
    elif intent == "fd_interest":
        result = await get_fd_interest_rate()
        return {"tool_result": result["message"]}

    return {"tool_result": None}


async def llm_node(state: AgentState):

    query = state["query"]
    tool_result = state.get("tool_result")

    if tool_result:
        prompt = f"User asked: {query}. Tool result: {tool_result}"
    else:
        prompt = query

    history = state.get("history") or []

    response = await ask_llm(prompt, history=history)

    return {"response": response}


def build_graph():

    graph = StateGraph(AgentState)

    graph.add_node("validate", validation_node)
    graph.add_node("intent", intent_node)
    graph.add_node("tool", tool_node)
    graph.add_node("llm", llm_node)

    graph.set_entry_point("validate")

    graph.add_edge("validate", "intent")
    graph.add_edge("intent", "tool")
    graph.set_finish_point("tool")

    return graph.compile()


agent_graph = build_graph()


async def run_agent_stream(query: str, history: Optional[list] = None):
    logger.info("Running agent (streaming)")

    result = await agent_graph.ainvoke(
        {
            "query": query,
            "intent": None,
            "tool_result": None,
            "response": None,
            "history": history or [],
        }
    )

    tool_result = result.get("tool_result")
    if tool_result:
        prompt = f"User asked: {query}. Tool result: {tool_result}"
    else:
        prompt = query

    async for chunk in ask_llm(prompt, history=history):
        yield chunk

async def run_agent(query: str, history: Optional[list] = None) -> str:
    """Backward compatible blocking function that consumes the stream entirely."""
    res = ""
    async for chunk in run_agent_stream(query, history=history):
        res += chunk
    return res