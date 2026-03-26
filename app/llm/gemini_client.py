"""
Gemini LLM service wrapper (Fallback provider).
"""

import google.generativeai as genai
from app.core.config import settings
from app.core.logger import logger

# Initialize Gemini
genai.configure(api_key=settings.GOOGLE_API_KEY)
# Unified Model Selection with Fallback
AVAILABLE_MODELS = ['gemini-1.5-flash', 'gemini-1.5-pro', 'gemini-1.0-pro']
model = None

for model_name in AVAILABLE_MODELS:
    try:
        model = genai.GenerativeModel(model_name)
        # We don't verify here as it needs a network call, we'll try-catch in the functions
        break
    except Exception:
        continue

if not model:
    logger.error("❌ Failed to initialize any Gemini model.")

async def route_intent_with_gemini(query: str, history: list = None) -> dict:
    """
    Fast non-streaming call to Gemini-Flash for intent classification.
    Returns a JSON-formatted intent and metadata.
    """
    try:
        logger.info(f"♊ Gemini Routing | Query: {query}")
        
        ROUTING_PROMPT = (
            "Classify the banking query into ONE of these intents: "
            "balance, transactions, credit_limit, block_card, order_checkbook, "
            "fd_interest, icici_fd_info, calculate_emi, online_loan_benefits, "
            "loan_benefits, loan_overview, apply_loan, icici_loan_info, "
            "icici_kcc_info, loan_eligibility, market_index, stock_quote, "
            "sip_calculate, ipo_updates, atm_locator, branch_locator, "
            "locker_info, contact_care, recharge_mobile, utility_bills, general.\n\n"
            "Return ONLY a JSON object: {\"intent\": \"intent_name\", \"category\": \"loan/account/etc\"}"
        )

        # We use a dedicated prompt for routing
        full_prompt = f"{ROUTING_PROMPT}\n\nUSER QUERY: {query}"
        
        # Non-streaming for faster structured data parsing
        response = await model.generate_content_async(full_prompt)
        
        import json
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
        
    except Exception as e:
        logger.error(f"Gemini routing failed: {e}")
        return {"intent": "general", "category": "unknown"}

async def ask_gemini(prompt: str, history: list = None):
    """
    Query Gemini model (Fallback).
    """
    try:
        logger.info(f"♊ Gemini Request (Fallback) | Prompt Length: {len(prompt)} chars")
        
        SYSTEM_PROMPT = (
            "You are a helpful voice banking assistant for Indian users. "
            "You answer questions about account balance, recent transactions, credit limit, "
            "blocking debit card, ordering checkbook, FD interest rates, and loan information.\n\n"
            "CRITICAL — OUTPUT FORMAT RULES:\n"
            "- NEVER use Markdown: no ** bold **, no bullet points, no numbered lists.\n"
            "- Speak in natural, flowing sentences.\n"
            "- For currency, say 'rupees' or 'minus rupees'.\n"
            "- Keep responses concise and friendly.\n"
            "- IMPORTANT: If you provide a URL, keep it at the end. Do NOT spell out 'dot' or 'slash'.\n"
            "- IMPORTANT: Advise for loan/FD: 'For further detailed information, one of our bank executives will reach back to you shortly'.\n"
            "- SECURITY: Remind users: 'ICICI Bank will never ask for your PIN or OTP over the phone'.\n"
            "- End with: 'Is there anything else I can help you with?'"
        )

        chat_session = model.start_chat(history=[])
        
        # We wrap the system prompt into the first message or use a specialized system_instruction if supported
        full_prompt = f"SYSTEM INSTRUCTIONS:\n{SYSTEM_PROMPT}\n\nUSER QUERY:\n{prompt}"
        
        response = await chat_session.send_message_async(full_prompt, stream=True)
        
        logger.info("📡 Gemini Stream Started")
        async for chunk in response:
            if chunk.text:
                yield chunk.text
                
        logger.info("✅ Gemini Stream Complete")

    except Exception as e:
        logger.error(f"Gemini streaming call failed: {e}")
        raise
