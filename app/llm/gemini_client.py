"""
Gemini LLM service wrapper (Fallback provider).
"""

import google.generativeai as genai
from app.core.config import settings
from app.core.logger import logger

# Initialize Gemini
genai.configure(api_key=settings.GOOGLE_API_KEY)

# We use a list of models to try if one fails with a 404 (common in some regions/API versions)
AVAILABLE_MODELS = ['gemini-1.5-flash', 'gemini-1.5-flash-latest', 'gemini-pro', 'gemini-1.0-pro']

async def route_intent_with_gemini(query: str, history: list = None) -> dict:
    """
    Fast non-streaming call to Gemini-Flash for intent classification.
    Returns a JSON-formatted intent and metadata.
    """
    for model_name in AVAILABLE_MODELS:
        try:
            logger.info(f"♊ Gemini Routing | Query: {query} | Model: {model_name}")
            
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

            full_prompt = f"{ROUTING_PROMPT}\n\nUSER QUERY: {query}"
            
            # Re-initialize model here to ensure we use the specific model_name
            temp_model = genai.GenerativeModel(model_name)
            response = await temp_model.generate_content_async(full_prompt)
            
            import json
            text = response.text.replace("```json", "").replace("```", "").strip()
            return json.loads(text)
            
        except Exception as e:
            logger.warning(f"⚠️ Gemini routing failed for {model_name}: {e}")
            if "404" in str(e) or "not found" in str(e).lower():
                continue # Try next model
            break # Fatal or other error
            
    return {"intent": "general", "category": "unknown"}

async def ask_gemini(prompt: str, history: list = None):
    """
    Query Gemini model (Fallback).
    """
    for model_name in AVAILABLE_MODELS:
        try:
            logger.info(f"♊ Gemini Request (Fallback) | Model: {model_name}")
            
            SYSTEM_PROMPT = (
                "You are a helpful voice banking assistant for Indian users. "
                "You answer questions about account balance, recent transactions, credit limit, "
                "blocking debit card, ordering checkbook, FD interest rates, and loan information.\n\n"
                "CRITICAL — OUTPUT FORMAT RULES:\n"
                "- NEVER use Markdown: no ** bold **, no bullet points, no numbered lists.\n"
                "- Speak in natural, flowing sentences.\n"
                "- For currency, say 'rupees' or 'minus rupees'.\n"
                "- Keep responses concise and friendly.\n"
                "- IMPORTANT: Immediately after answering the core query, mention: 'Based on your query, we have registered your request and one of our bank executives will reach back to you shortly'.\n"
                "- IMPORTANT: After the callback phrase, provide the official URL for that product (e.g. 'https://www.icicibank.com/...'). Do NOT spell out 'dot' or 'slash'. Keep URLs at the end of the informative block.\n"
                "- SECURITY: Always remind users: 'Remember, ICICI Bank will never ask for your PIN or OTP over the phone or in person'.\n"
                "- End every response with: 'Is there anything else I can help you with?'"
            )

            temp_model = genai.GenerativeModel(model_name)
            chat_session = temp_model.start_chat(history=[])
            full_prompt = f"SYSTEM INSTRUCTIONS:\n{SYSTEM_PROMPT}\n\nUSER QUERY:\n{prompt}"
            
            response = await chat_session.send_message_async(full_prompt, stream=True)
            
            logger.info(f"📡 Gemini Stream Started | Model: {model_name}")
            async for chunk in response:
                if chunk.text:
                    yield chunk.text
            
            logger.info("✅ Gemini Stream Complete")
            return # Success! Exit the function
            
        except Exception as e:
            logger.warning(f"⚠️ Gemini streaming failed for {model_name}: {e}")
            if "404" in str(e) or "not found" in str(e).lower():
                continue # Try next model
            raise # Fatal error
