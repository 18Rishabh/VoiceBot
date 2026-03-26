"""
Gemini LLM service wrapper (Fallback provider).
"""

import google.generativeai as genai
from app.core.config import settings
from app.core.logger import logger

# Initialize Gemini
genai.configure(api_key=settings.GOOGLE_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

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
