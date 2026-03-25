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

        logger.info("Calling OpenAI model")
        
        messages = [{"role": "system", "content": "You are a helpful voice banking assistant. You can answer questions about account balance, recent transactions, credit limit, blocking debit card, ordering checkbook, and FD interest rates. If the user asks for something else or anything unrelated to banking, politely decline.Always respond in a conversational and friendly tone. Now you will be assisting for indian users so respond in a way that is culturally appropriate for indian users and amount should be in rupees."}]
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

        async for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    except Exception as e:
        logger.error(f"OpenAI streaming call failed: {e}")
        raise