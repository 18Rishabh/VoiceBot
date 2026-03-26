"""
OpenAI LLM service wrapper.
"""

from openai import AsyncOpenAI

from app.core.config import settings
from app.core.logger import logger


client = AsyncOpenAI(
    api_key=settings.OPENAI_API_KEY
)


async def ask_llm(prompt: str, history: list = None) -> str:
    """
    Query OpenAI model.

    Args:
        prompt: user prompt

    Returns:
        model response
    """

    try:
        logger.info(f"🤖 LLM Request | Prompt Length: {len(prompt)} chars")
        
        SYSTEM_PROMPT = (
            "You are a helpful voice banking assistant for Indian users. "
            "You answer questions about account balance, recent transactions, credit limit, "
            "blocking debit card, ordering checkbook, FD interest rates, and loan information (including latest ICICI Bank loan details). "
            "For anything unrelated to banking, politely decline.\n\n"
            "CRITICAL — OUTPUT FORMAT RULES (this is a VOICE assistant, not a chat app):\n"
            "- NEVER use Markdown: no ** bold **, no bullet points (- or *), no numbered lists, no ## headings, no backticks.\n"
            "- Speak in natural, flowing sentences as if talking to a person face to face.\n"
            "- For lists (e.g. transactions), say them verbally: 'Your first transaction was... your second was... and your third was...'\n"
            "- For currency amounts, say them naturally: '50 rupees' or 'minus 50 rupees'.\n"
            "- For date ranges or percentages, say them as words: 'eight point five to nine percent'.\n"
            "- Keep responses concise and friendly. Do not use colons to introduce lists.\n"
            "- IMPORTANT: Whenever you discuss loan or FD info, include the official URL specifically for that product provided in the tool result (e.g. 'https://www.icicibank.com/...'). Do NOT spell out 'dot' or 'slash' in the text output; the TTS system will handle it. Keep URLs at the end of the informative sentence.\n"
            "- IMPORTANT: Ensure you mention the phrase 'For further detailed information, we have registered your request and one of our bank executives will reach back to you shortly' for all loan and FD inquiries.\n"
            "- SECURITY: As a Kiosk assistant, always remind users once per session or when appropriate: 'Remember, ICICI Bank will never ask for your PIN or OTP over the phone or in person'.\n"
            "- KIOSK EXPERIENCE: Be helpful beyond just the query. Offer to assist with other things like ATMs, branch locations, or mobile banking after answering.\n"
            "- End every common response with a warm, brief closing like 'Is there anything else I can help you with?'"
        )
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            for user_msg, assistant_msg in history:
                if user_msg:
                    messages.append({"role": "user", "content": user_msg})
                if assistant_msg:
                    messages.append({"role": "assistant", "content": assistant_msg})
        
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            stream=True
        )

        logger.info("📡 LLM Stream Started")
        token_count = 0
        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                token_count += 1
                yield chunk.choices[0].delta.content
        logger.info(f"✅ LLM Stream Complete | Total chunks: {token_count}")

    except Exception as e:
        logger.error(f"OpenAI streaming call failed: {e}")
        raise

async def route_intent_with_openai(query: str, history: list = None) -> dict:
    """
    Non-streaming fast call to OpenAI for intent classification.
    """
    try:
        logger.info(f"🤖 OpenAI Routing | Query: {query}")
        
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

        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": ROUTING_PROMPT},
                {"role": "user", "content": query}
            ],
            response_format={ "type": "json_object" }
        )
        
        import json
        return json.loads(response.choices[0].message.content)
        
    except Exception as e:
        logger.error(f"OpenAI routing failed: {e}")
        return {"intent": "general", "category": "unknown"}