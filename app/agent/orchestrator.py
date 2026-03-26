"""
LangGraph Agent Orchestrator.
"""

from typing import TypedDict, List, Optional, AsyncGenerator, Union

from langgraph.graph import StateGraph

from app.llm.llm_manager import ask_llm_with_fallback, route_intent
from app.validation.query_validator import validate_query
from app.tools.account_tool import (
    get_account_balance,
    get_recent_transactions,
    get_credit_limit,
    block_debit_card,
    order_checkbook,
    get_fd_interest_rate
)
from app.tools.loan_tool import (
    check_loan_eligibility,
    get_loan_interest_rates,
    calculate_loan_emi,
    apply_for_loan,
    get_icici_loan_info,
    get_icici_kcc_info,
    get_all_loan_categories,
    get_icici_loan_benefits,
    get_online_pl_advantages,
    universal_bank_search
)
from app.tools.investment_tool import (
    get_market_indices,
    get_stock_quote,
    calculate_sip_returns,
    get_ipo_updates
)
from app.tools.support_tool import (
    get_nearest_branch,
    get_atm_status,
    get_contact_support,
    get_locker_availability
)
from app.tools.bill_pay_tool import (
    get_due_bills,
    pay_utility_bill,
    recharge_prepaid_mobile
)
from app.core.logger import logger

# Mapping of intents to natural filler phrases (Speculative Execution)
FILLER_PHRASES = {
    "loan_overview": "Sure, let me fetch the latest loan options for you...",
    "icici_loan_info": "Just a moment while I look up the official ICICI loan details for you...",
    "fd_interest": "Accessing the latest fixed deposit rates now...",
    "account_info": "Getting your account information ready...",
    "calculate_emi": "One second, I'll calculate those E M I details for you...",
    "atm_locator": "Searching for the nearest I C I C I A T Ms...",
    "branch_locator": "Finding the closest branches for you...",
    "apply_loan": "I can certainly help with your loan application. Let me get the requirements...",
    "online_loan_benefits": "Let me pull up the benefits of our online loan process...",
    "balance": "One moment, let me fetch your current account balance...",
    "transactions": "Looking up your recent transactions for you...",
    "loan_rates": "Accessing the latest interest rates for our loan products...",
    "loan_eligibility": "Checking your eligibility for an I C I C I loan now...",
    "stock_quote": "Fetching the latest market price for that stock...",
    "recharge_mobile": "Ready to help with your mobile recharge. Accessing the payment gateway...",
    "icici_fd_info": "Accessing the latest official I C I C I fixed deposit rates for you...",
    "fd_interest": "Accessing the latest official I C I C I fixed deposit rates for you...",
    "icici_loan_info": "Just a moment while I look up the official I C I C I loan details for you...",
    "icici_kcc_info": "Fetching the official details about the Kisan Credit Card or K C C for you...",
    "general": "One moment, I'm reaching out to our banking portal to get that information for you...",
}


class AgentState(TypedDict):

    query: str
    intent: Optional[str]
    tool_result: Optional[str]
    response: Optional[str]
    history: Optional[list]


def get_fast_speculative_intent(query: str) -> Optional[str]:
    """
    Ultra-fast synchronous keyword matcher for INSTANT filler phrases.
    This doesn't need to be perfect; the LLM will do the real routing.
    """
    q = query.lower()
    if any(word in q for word in ["kisan", "kcc", "farmer"]): return "icici_kcc_info"
    if "loan" in q or "emi" in q or "eligibility" in q: 
        if "emi" in q: return "calculate_emi"
        return "icici_loan_info"
    if "fd" in q or "interest" in q or "rate" in q: return "icici_fd_info"
    if "balance" in q: return "balance"
    if "transaction" in q: return "transactions"
    if "credit" in q or "limit" in q: return "credit_limit"
    if "block" in q or "lost" in q: return "block_card"
    if "check" in q: return "order_checkbook"
    if any(word in q for word in ["bill", "recharge", "electricity"]): return "utility_bills"
    return "general"

async def validation_node(state: AgentState):

    validate_query(state["query"])

    return state


async def identify_intent(query: str) -> dict:
    """Async helper for semantic intent identification using LLM."""
    return await route_intent(query)

async def intent_node(state: AgentState):
    return await identify_intent(state["query"])


async def tool_node(state: AgentState):

    intent = state.get("intent")
    
    logger.info(f"🛠️ Tool Calling | Intent: {intent}")
    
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
    elif intent == "fd_interest" or intent == "icici_fd_info":
        result = await get_fd_interest_rate()
        return {"tool_result": str(result)}
    
    # --- LOAN TOOLS ---
    elif intent == "loan_eligibility":
        result = await check_loan_eligibility("12345")
        return {"tool_result": f"Eligibility: {result['eligible']}, Max Amount: {result['max_amount']}. {result['message']}"}
    elif intent == "loan_rates":
        result = await get_loan_interest_rates()
        return {"tool_result": str(result)}
    elif intent == "calculate_emi":
        # Hardcoding some values for demo/simulated use case
        result = await calculate_loan_emi(1000000, 60, 10.5) 
        return {"tool_result": f"Monthly EMI for 10L for 5 years: {result['monthly_emi']}. Total: {result['total_payment']}"}
    elif intent == "apply_loan":
        result = await apply_for_loan("12345", 500000, "Personal")
        return {"tool_result": result["message"]}
    elif intent == "icici_loan_info":
        result = await get_icici_loan_info()
        return {"tool_result": str(result)}
    elif intent == "icici_kcc_info":
        result = await get_icici_kcc_info()
        return {"tool_result": str(result)}
    elif intent == "loan_overview":
        result = await get_all_loan_categories()
        return {"tool_result": str(result)}
    elif intent == "loan_benefits":
        result = await get_icici_loan_benefits()
        return {"tool_result": str(result)}
    elif intent == "online_loan_benefits":
        result = await get_online_pl_advantages()
        return {"tool_result": str(result)}
    elif intent == "general" or intent == "search" or intent == "unknown":
        # New: Use universal search for any topic the LLM isn't sure about
        result = await universal_bank_search(state["query"])
        return {"tool_result": str(result)}
        
    # --- INVESTMENT TOOLS ---
    elif intent == "market_index":
        result = await get_market_indices()
        return {"tool_result": str(result)}
    elif intent == "stock_quote":
        # Extracting stock name would need more logic, defaulting for demo
        result = await get_stock_quote("RELIANCE") 
        return {"tool_result": str(result)}
    elif intent == "sip_calculate":
        result = await calculate_sip_returns(5000, 10)
        return {"tool_result": result["message"]}
    elif intent == "ipo_updates":
        result = await get_ipo_updates()
        return {"tool_result": str(result)}

    # --- SUPPORT TOOLS ---
    elif intent == "branch_locator":
        result = await get_nearest_branch("Downtown")
        return {"tool_result": f"Nearest Branch: {result['branch_name']}, Address: {result['address']}, Dist: {result['distance']}"}
    elif intent == "atm_locator":
        result = await get_atm_status("Downtown")
        return {"tool_result": f"ATM at {result['location']} is {result['status']}. Cash: {result['cash_availability']}"}
    elif intent == "locker_info":
        result = await get_locker_availability("Main Branch")
        return {"tool_result": str(result)}
    elif intent == "contact_care":
        result = await get_contact_support()
        return {"tool_result": f"Call {result['customer_care_number']} or email {result['email']}. {result['service_msg']}"}

    # --- BILL PAY TOOLS ---
    elif intent == "utility_bills":
        result = await get_due_bills("12345")
        return {"tool_result": f"You have {len(result['due_bills'])} bills due. Total: {result['total_due']}. Bills: {result['due_bills']}"}
    elif intent == "recharge_mobile":
        # Simulating a default recharge for demo
        result = await recharge_prepaid_mobile("12345", "9876543210", "Unlimited 249")
        return {"tool_result": f"Plan {result['plan']} for {result['mobile_number']} is {result['status']}."}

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


async def run_agent_stream(query: str, history: Optional[list] = None) -> AsyncGenerator[Union[dict, str], None]:
    """
    V15.0 Speculative: Yields INTENT first so the UI can speak a filler,
    then runs the tool and streams the final LLM response.
    """
    logger.info("Running agent (speculative stream)")

    # 1. Determine Intent (Speculative step for INSTANT filler)
    # We use a fast keyword match first so the voice starts IMMEDIATELY
    fast_intent = get_fast_speculative_intent(query)
    if fast_intent in FILLER_PHRASES:
        logger.info(f"⚡ Instant Filler Triggered | Intent: {fast_intent}")
        yield {"type": "intent", "value": fast_intent, "filler": FILLER_PHRASES[fast_intent]}

    # 2. Determine Real Intent (LLM-based for tool accuracy)
    intent_data = await identify_intent(query)
    intent = intent_data.get("intent")

    # 2. Run the full graph for tool execution
    result = await agent_graph.ainvoke({
        "query": query,
        "intent": intent,
        "tool_result": None,
        "history": history or [],
    })

    tool_result = result.get("tool_result")
    if tool_result:
        prompt = f"User asked: {query}. Tool result: {tool_result}"
        logger.info(f"🔧 Tool Result: {tool_result[:100]}...")
    else:
        prompt = query

    # 3. Stream the final LLM response
    logger.info("Calling LLM with fallback strategy (streaming)")
    async for chunk in ask_llm_with_fallback(prompt, history=history):
        yield chunk

async def run_agent(query: str, history: Optional[list] = None) -> str:
    """Backward compatible blocking function that consumes the stream entirely."""
    res = ""
    async for chunk in run_agent_stream(query, history=history):
        if isinstance(chunk, str):
            res += chunk
    return res