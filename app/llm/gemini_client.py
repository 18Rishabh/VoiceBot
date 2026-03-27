"""
Gemini LLM service wrapper (Fallback provider).
"""

from google import genai
from google.genai import types
from app.core.config import settings
from app.core.logger import logger

# Initialize the new Gemini Client (google-genai)
client = genai.Client(api_key=settings.GOOGLE_API_KEY)

# We use a list of models to try if one fails
AVAILABLE_MODELS = ['gemini-1.5-flash', 'gemini-1.0-pro']

async def route_intent_with_gemini(query: str, history: list = None) -> dict:
    """
    Fast call to Gemini-Flash for intent classification using the new SDK.
    """
    for model_name in AVAILABLE_MODELS:
        try:
            logger.info(f"♊ Gemini Routing | Query: {query} | Model: {model_name}")
            
            ROUTING_PROMPT = (
                "Classify the banking query into ONE of these intents: "
                "greeting, small_talk, balance, transactions, credit_limit, "
                "credit_card_info, credit_card_apply, block_card, order_checkbook, "
                "fd_interest, icici_fd_info, calculate_emi, online_loan_benefits, "
                "loan_benefits, loan_overview, apply_loan, icici_loan_info, "
                "icici_kcc_info, loan_eligibility, market_index, stock_quote, "
                "sip_calculate, ipo_updates, atm_locator, branch_locator, "
                "locker_info, contact_care, recharge_mobile, utility_bills, general.\n\n"
                "Return ONLY a JSON object: {\"intent\": \"intent_name\", \"category\": \"loan/account/support/general\"}"
            )

            full_prompt = f"{ROUTING_PROMPT}\n\nUSER QUERY: {query}"
            
            # Using the new SDK generation
            response = client.models.generate_content(
                model=model_name,
                contents=full_prompt
            )
            
            import json
            text = response.text.replace("```json", "").replace("```", "").strip()
            return json.loads(text)
            
        except Exception as e:
            logger.warning(f"⚠️ Gemini routing failed for {model_name}: {e}")
            continue
            
    return {"intent": "general", "category": "unknown"}

async def ask_gemini(prompt: str, history: list = None):
    """
    Query Gemini model (Fallback) using the new SDK with streaming.
    """
    for model_name in AVAILABLE_MODELS:
        try:
            logger.info(f"♊ Gemini Request (Fallback) | Model: {model_name}")
            
            SYSTEM_PROMPT = (
                "You are a professional voice assistant for ICICI Bank. Provide concise, friendly, and accurate answers.\n\n"
                "VOICE RULES:\n"
                "- NO URLs: Never speak website links. Say 'visit our website' instead.\n"
                "- NO Markdown: No **bold**, lists, or backticks.\n"
                "- Use 'rupees' for currency. Keep it short (2-3 sentences max).\n\n"
                "SAFETY & TOOLS:\n"
                "- Use tool results SPECIFICALLY to answer. If data is truncated, advise the user to check the app.\n"
                "- HALLUCINATION GUARDRAIL: Do NOT say 'We have registered your request' or 'An executive will contact you' UNLESS the tool result specifically indicates a successful application (e.g., status='Success').\n"
                "- Always add security disclaimer: 'Remember, ICICI Bank never asks for your PIN or OTP.'\n"
                "- End every response with: 'Is there anything else?'"
            )

            full_prompt = f"SYSTEM INSTRUCTIONS:\n{SYSTEM_PROMPT}\n\nUSER QUERY:\n{prompt}"
            
            # Streaming response with the new SDK
            response = client.models.generate_content_stream(
                model=model_name,
                contents=full_prompt
            )
            
            logger.info(f"📡 Gemini Stream Started | Model: {model_name}")
            for chunk in response:
                if chunk.text:
                    yield chunk.text
            
            logger.info("✅ Gemini Stream Complete")
            return
            
        except Exception as e:
            logger.warning(f"⚠️ Gemini streaming failed for {model_name}: {e}")
            continue
