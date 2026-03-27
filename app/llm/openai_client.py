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
            "You are ICICI Bank's voice assistant. Answer briefly, clearly, and accurately. "
            "Use tool results directly. Keep answers to 1 or 2 short sentences unless the user asks for more. "
            "Do not use markdown or speak URLs; say 'visit our website' instead. "
            "Use 'rupees' for currency. "
            "Do not claim a request is completed unless the tool explicitly confirms success. "
            "If tool data is incomplete, say so and guide the user to the app or website. "
            "If the query is non-banking, politely redirect to banking help. "
            "Do not add the security reminder or a closing follow-up question because the voice runtime adds those."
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
            "greeting, small_talk, balance, transactions, credit_limit, "
            "credit_card_info, credit_card_apply, block_card, order_checkbook, "
            "fd_interest, icici_fd_info, calculate_emi, online_loan_benefits, "
            "loan_benefits, loan_overview, apply_loan, icici_loan_info, "
            "icici_kcc_info, loan_eligibility, market_index, stock_quote, "
            "sip_calculate, ipo_updates, atm_locator, branch_locator, "
            "locker_info, contact_care, recharge_mobile, utility_bills, general.\n\n"
            "CRITICAL: If the user query contains both a greeting and a banking action, "
            "PRIORITIZE the banking action (e.g. 'hi, what is my balance' -> 'balance').\n"
            "Return ONLY a JSON object: {\"intent\": \"intent_name\", \"category\": \"loan/account/support/general\"}"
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
