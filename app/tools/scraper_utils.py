"""
Scraper utilities for high-speed data retrieval.
Primary: Jina Reader (Hosted API)
Fallback: Playwright (Local Browser)
"""

import httpx

from app.core.config import settings
from app.core.logger import logger


async def scrape_url_hosted(url: str) -> str:
    """
    Scrapes a URL using Jina Reader (r.jina.ai).
    Returns cleaned Markdown content.
    """
    try:
        jina_url = f"https://r.jina.ai/{url}"
        logger.info(f"Hosted Scraping (Jina) | URL: {url}")

        headers = {
            "Accept": "text/event-stream" if settings.JINA_API_KEY else "application/json",
        }
        if settings.JINA_API_KEY:
            headers["Authorization"] = f"Bearer {settings.JINA_API_KEY}"

        async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
            response = await client.get(jina_url, headers=headers)
            response.raise_for_status()

        return response.text[:6000]

    except Exception as e:
        logger.error(f"Hosted Scraping Failed: {e}")
        return None


async def get_clean_content(url: str, local_fallback_func=None) -> str:
    """
    Universal scraper entry point.
    Tries Hosted first, then Local Fallback.
    """
    if settings.SCRAPER_PROVIDER == "hosted":
        content = await scrape_url_hosted(url)

        if content:
            return content

        logger.warning(f"Hosted scraper failed for {url}. Attempting local fallback...")

    if local_fallback_func:
        return await local_fallback_func(url)

    return "Error: Could not retrieve data from the website."
