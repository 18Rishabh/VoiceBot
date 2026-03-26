"""
Scraper Utilities for high-speed data retrieval.
Primary: Jina Reader (Hosted API)
Fallback: Playwright (Local Browser)
"""

import requests
import asyncio
from app.core.config import settings
from app.core.logger import logger

def scrape_url_hosted(url: str) -> str:
    """
    Scrapes a URL using Jina Reader (r.jina.ai).
    Returns cleaned Markdown content.
    """
    try:
        # Jina Reader prefix
        jina_url = f"https://r.jina.ai/{url}"
        logger.info(f"🌐 Hosted Scraping (Jina) | URL: {url}")
        
        headers = {
            "Accept": "text/event-stream" if settings.JINA_API_KEY else "application/json",
        }
        if settings.JINA_API_KEY:
            headers["Authorization"] = f"Bearer {settings.JINA_API_KEY}"
            
        response = requests.get(jina_url, headers=headers, timeout=15)
        response.raise_for_status()
        
        # Jina returns the content directly in the body
        content = response.text
        
        # Basic trimming if too long for LLM
        return content[:6000]
        
    except Exception as e:
        logger.error(f"❌ Hosted Scraping Failed: {e}")
        return None

async def get_clean_content(url: str, local_fallback_func=None) -> str:
    """
    Universal scraper entry point.
    Tries Hosted first, then Local Fallback.
    """
    if settings.SCRAPER_PROVIDER == "hosted":
        # Run sync requests in thread pool to avoid blocking async loop
        loop = asyncio.get_running_loop()
        content = await loop.run_in_executor(None, scrape_url_hosted, url)
        
        if content:
            return content
            
        logger.warning(f"⚠️ Hosted scraper failed for {url}. Attempting local fallback...")

    if local_fallback_func:
        return await local_fallback_func(url)
    
    return "Error: Could not retrieve data from the website."
