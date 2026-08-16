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
    "greeting": "Hello! I am your ICICI Bank assistant. How can I help you today?",
    "small_talk": "I am a professional banking assistant here to help with your ICICI Bank needs.",
    "loan_overview": "Give me a moment, I am just fetching.",
    "icici_loan_info": "Give me a moment, I am just fetching.",
    "fd_interest": "Give me a moment, I am just fetching.",
    "account_info": "Give me a moment, I am just fetching.",
    "calculate_emi": "Give me a moment, I am just fetching.",
    "atm_locator": "Give me a moment, I am just fetching.",
    "branch_locator": "Give me a moment, I am just fetching.",
    "apply_loan": "Give me a moment, I am just fetching.",
    "online_loan_benefits": "Give me a moment, I am just fetching.",
    "balance": "Give me a moment, I am just fetching.",
    "transactions": "Give me a moment, I am just fetching.",
    "loan_rates": "Give me a moment, I am just fetching.",
    "loan_eligibility": "Give me a moment, I am just fetching.",
    "stock_quote": "Give me a moment, I am just fetching.",
    "recharge_mobile": "Give me a moment, I am just fetching.",
    "icici_fd_info": "Give me a moment, I am just fetching.",
    "icici_kcc_info": "Give me a moment, I am just fetching.",
    "credit_card_info": "Let me look up our ICICI card options for you.",
    "credit_card_apply": "I can help with that. Let me find the application details.",
    "general": "Give me a moment, I am just fetching.",
}


class AgentState(TypedDict):

    query: str
    intent: Optional[str]
    tool_result: Optional[str]
    response: Optional[str]
    history: Optional[list]


DIRECT_RESPONSE_INTENTS = {
    "balance",
    "credit_limit",
    "block_card",
    "order_checkbook",
    "calculate_emi",
    "branch_locator",
    "atm_locator",
    "contact_care",
    "recharge_mobile",
    "utility_bills",
}


def get_fast_speculative_intent(query: str) -> Optional[str]:
    """
    V16.0 Combined Query Router (Rule-based Layer)
    Returns a specific intent for common patterns instantly, skipping LLM costs.
    """
    q = query.lower().strip()
    
    # 1. GREETINGS & SMALL TALK (Rules)
    greetings = ["hi", "hello", "hey", "good morning", "good afternoon", "good evening", "namaste", "how are you"]
    if any(q.startswith(g) or q == g for g in greetings):
        return "greeting"

    identity = ["who are you", "what is your name", "what can you do", "help me", "your purpose"]
    if any(i in q for i in identity):
        return "small_talk"

    # 2. CLEAR BANKING KEYWORDS (Rules)
    if any(word in q for word in ["kisan", "kcc", "farmer"]): 
        return "icici_kcc_info"
    
    if "balance" in q: return "balance"
    if "transaction" in q or "statement" in q: return "transactions"
    
    # NEW: Specific Credit Card vs Limit
    if "credit" in q:
        if any(w in q for w in ["limit", "available", "how much", "status"]):
            return "credit_limit"
        if any(w in q for w in ["apply", "get", "application", "steps"]):
            return "credit_card_apply"
        return "credit_card_info"
        
    if "card" in q:
        if any(w in q for w in ["apply", "get", "application", "steps"]):
            return "credit_card_apply"
        return "credit_card_info"

    if "block" in q or "lost" in q or "stolen" in q: return "block_card"
    if "check" in q or "cheque" in q: return "order_checkbook"
    if any(word in q for word in ["bill", "recharge", "electricity"]): return "utility_bills"
    
    # 3. LOAN & FD (Rules)
    if "loan" in q or "emi" in q or "eligibility" in q: 
        if "emi" in q: return "calculate_emi"
        return "icici_loan_info"
    if "fd" in q or "interest" in q or "rate" in q: return "icici_fd_info"
    
    # 🎯 V18.7: BANKING KEYWORDS (Sub-100ms Latency) - Drive-Thru Style
    # Allows bypassing LLM for common path interactions
    banking_rules = [
        (r"\b(balance|money|funds|how much)\b", "balance"),
        (r"\b(transactions|statement|history|recent)\b", "transactions"),
        (r"\b(credit card|apply for card|need a card)\b", "credit_card_apply"),
        (r"\b(block|lost|stolen)\b", "block_card"),
        (r"\b(kisan|kcc|agriculture loan|farmer)\b", "icici_kcc_info"),
        (r"\b(home loan|house loan)\b", "icici_loan_info"),
        (r"\b(personal loan|instant loan)\b", "online_loan_benefits"),
        (r"\b(fd|fixed deposit|interest rate)\b", "icici_fd_info"),
        (r"\b(branch|location|where is)\b", "branch_locator"),
        (r"\b(atm|cash machine)\b", "atm_locator"),
        (r"\b(call|contact|customer care|help)\b", "contact_care")
    ]
    import re
    for pattern, intent in banking_rules:
        if re.search(pattern, q):
            return intent

    return None # Hand over to LLM for semantic routing

async def validation_node(state: AgentState):

    validate_query(state["query"])

    return state


async def identify_intent(query: str) -> dict:
    """
    V16.0 Intelligent Semantic Router
    Combines rule-based speed with LLM-based depth.
    """
    # Try Rules first
    rule_intent = get_fast_speculative_intent(query)
    if rule_intent:
        logger.info(f"⚡ Rule-based Router Match: {rule_intent}")
        return {"intent": rule_intent, "category": "general" if rule_intent in ["greeting", "small_talk"] else "banking"}

    # Fallback to LLM for complex semantic queries
    return await route_intent(query)

async def intent_node(state: AgentState):
    return await identify_intent(state["query"])


async def tool_node(state: AgentState):

    intent = state.get("intent")
    
    logger.info(f"🛠️ Tool Calling | Intent: {intent}")
    
    def truncate_result(res: str, max_len: int = 2000) -> str:
        """Helper to keep context manageable for real-time voice."""
        if len(res) <= max_len: return res
        return res[:max_len] + "... [Result Truncated for Latency]"
    
    if intent == "balance":
        result = await get_account_balance("12345")
        return {"tool_result": str(result["balance"])}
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
        return {"tool_result": truncate_result(str(result))}
    elif intent == "credit_card_info" or intent == "credit_card_apply":
        # Routes to Universal Search for live ICICI card details
        result = await universal_bank_search(state["query"])
        return {"tool_result": truncate_result(str(result))}
    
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
        return {"tool_result": truncate_result(str(result))}
    elif intent == "icici_kcc_info":
        result = await get_icici_kcc_info()
        return {"tool_result": truncate_result(str(result))}
    elif intent == "loan_overview":
        result = await get_all_loan_categories()
        return {"tool_result": truncate_result(str(result))}
    elif intent == "loan_benefits":
        result = await get_icici_loan_benefits()
        return {"tool_result": truncate_result(str(result))}
    elif intent == "online_loan_benefits":
        result = await get_online_pl_advantages()
        return {"tool_result": truncate_result(str(result))}
    elif intent == "general" or intent == "search" or intent == "unknown":
        # New: Use universal search for any topic the LLM isn't sure about
        result = await universal_bank_search(state["query"])
        return {"tool_result": truncate_result(str(result))}
        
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


def get_direct_tool_response(intent: Optional[str], tool_result: Optional[str]) -> Optional[str]:
    """
    Skip the final LLM hop for deterministic tool outputs that are already
    short enough to speak directly.
    """
    if intent in DIRECT_RESPONSE_INTENTS and tool_result:
        return str(tool_result)
    return None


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

    tool_result = result.get("tool_result") if result else None
    direct_response = get_direct_tool_response(intent, tool_result)
    if direct_response:
        logger.info(f"⚡ Direct tool response used | Intent: {intent}")
        yield direct_response
        return

    if tool_result:
        prompt = f"User asked: {query}. Tool result: {tool_result}"
        logger.info(f"🔧 Tool Result: {str(tool_result)[:100]}...")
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
