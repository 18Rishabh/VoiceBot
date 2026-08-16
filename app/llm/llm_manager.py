"""
LLM Manager with Circuit Breaker and Fallback logic.
Ensures that the primary LLM (OpenAI) responds within 2s, or flips to Fallback (Gemini).
"""

import asyncio
import time
from typing import AsyncGenerator, Optional

from app.core.logger import logger
from app.llm.openai_client import ask_llm as ask_openai, route_intent_with_openai
from app.llm.gemini_client import ask_gemini, route_intent_with_gemini

async def route_intent(query: str, history: list = None) -> dict:
    """
    Semantic router prioritizing OpenAI for reliability.
    Falls back to Gemini only on fatal OpenAI failure.
    """
    try:
        return await route_intent_with_openai(query, history)
    except Exception as e:
        logger.warning(f"⚠️ OpenAI routing failed, trying Gemini: {e}")
        return await route_intent_with_gemini(query, history)

# --- CIRCUIT BREAKER CONFIG ---
PRIMARY_TTFT_THRESHOLD = 10.0  # V3.1: Increased from 2s to prioritized OpenAI as requested
PRIMARY_PROVIDER = "openai"
FALLBACK_PROVIDER = "gemini"

async def ask_llm_with_fallback(prompt: str, history: Optional[list] = None) -> AsyncGenerator[str, None]:
    """
    Streams from the primary LLM (OpenAI) with a timeout-based fallback to Gemini.
    """
    start_time = time.time()
    openai_iter = ask_openai(prompt, history=history)
    
    try:
        # 1. Try to get the FIRST token from OpenAI within the threshold
        # We use an anext() combined with a timeout task
        try:
            first_token_task = asyncio.create_task(openai_iter.__anext__())
            first_token = await asyncio.wait_for(first_token_task, timeout=PRIMARY_TTFT_THRESHOLD)
            
            # If we reached here, OpenAI responded fast enough! (TTFT < Threshold)
            ttft = time.time() - start_time
            logger.info(f"🟢 LLM Success | Primary: {PRIMARY_PROVIDER} | TTFT: {ttft:.2f}s")
            
            yield first_token
            
            # Stream the rest of the response
            async for chunk in openai_iter:
                yield chunk
                
        except (asyncio.TimeoutError, Exception) as e:
            # 2. TRIGGER FALLBACK | OpenAI is slow or failed
            failure_reason = "Latency Timeout (>2s)" if isinstance(e, asyncio.TimeoutError) else str(e)
            logger.warning(f"🛡️ LLM Fallback Triggered! | Reason: {failure_reason}")
            
            # If there was a pending task, try to cancel it
            if 'first_token_task' in locals() and not first_token_task.done():
                first_token_task.cancel()

            # Start the Gemini stream instead
            async for chunk in ask_gemini(prompt, history=history):
                yield chunk

    except Exception as e:
        logger.error(f"❌ LLM Fatal Failure on both providers: {e}")
        yield "I'm sorry, I'm having trouble connecting to my brain right now. Please try again soon."
