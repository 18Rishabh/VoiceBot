from app.core.logger import logger
import requests
from bs4 import BeautifulSoup
import asyncio
from concurrent.futures import ThreadPoolExecutor
from playwright.async_api import async_playwright

executor = ThreadPoolExecutor(max_workers=3)

def _scrape_url_sync(url: str) -> str:
    """Synchronous helper for requests and BeautifulSoup."""
    try:
        logger.info(f"🕸️ Data Fetch Happening (Fallback) | URL: {url}")
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        
        logger.info(f"🔄 Processing Response | Status: {response.status_code}")
        
        soup = BeautifulSoup(response.text, 'html.parser')
        for tag in soup(['script', 'style', 'header', 'footer', 'nav', 'form']):
            tag.decompose()
        clean_text = soup.get_text(separator='\n')
        result = '\n'.join(line.strip() for line in clean_text.splitlines() if line.strip())[:5000]
        logger.info(f"✅ Data Fetch Complete | Extracted {len(result)} chars")
        return result
    except Exception as e:
        logger.error(f"❌ Scraper error: {e}")
        return f"Error: {e}"

async def scrape_live(url: str) -> str:
    """Async scraper using Playwright to handle JavaScript-rendered content."""
    try:
        logger.info(f"🌐 Data Fetch Happening (Dynamic) | URL: {url}")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=20000)
            rendered_content = await page.content()
            await browser.close()
            
            logger.info("🔄 Processing Dynamic Response")
            
            soup = BeautifulSoup(rendered_content, 'html.parser')
            for tag in soup(['script', 'style', 'header', 'footer', 'nav', 'form']):
                tag.decompose()
            
            result = '\n'.join(line.strip() for line in soup.get_text(separator='\n').splitlines() if line.strip())[:5000]
            logger.info(f"✅ Data Fetch Complete | Extracted {len(result)} chars")
            return result
    except Exception as e:
        logger.error(f"⚠️ Playwright failed, falling back to basic Requests: {e}")
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(executor, _scrape_url_sync, url)

async def get_account_balance(account_id: str):
    """
    Simulated backend banking API.

    Args:
        account_id: customer account

    Returns:
        balance information
    """

    logger.info("Fetching account balance")
    import random
    return {
        "account_id": account_id,
        "balance": random.randint(10000, 1000000)
    }

async def get_recent_transactions(account_id: str):
    logger.info("Fetching recent transactions")
    return {
        "account_id": account_id,
        "transactions": [
            {"date": "2026-02-01", "description": "Grocery Store", "amount": -50.00},
            {"date": "2026-02-02", "description": "Salary", "amount": 2500.00},
            {"date": "2026-02-03", "description": "Electric Bill", "amount": -100.00}
        ]
    }

async def get_credit_limit(account_id: str):
    logger.info("Fetching credit limit")
    import random
    return {
        "account_id": account_id,
        "credit_limit":  random.randint(60000, 1000000),
        "available_credit": random.randint(10000, 50000)
    }

async def block_debit_card(account_id: str):
    logger.info("Blocking debit card")
    return {
        "account_id": account_id,
        "status": "Success",
        "message": "Please provide your debit card number to block it.I also need some details like your name and date of birth to verify your identity. Once verified, your debit card will be blocked."
    }

async def order_checkbook(account_id: str):
    logger.info("Ordering checkbook")
    return {
        "account_id": account_id,
        "status": "Ordered",
        "message": "A new checkbook has been ordered and will be delivered in 3-5 business days."
    }

async def get_fd_interest_rate():
    """
    Real-time scraping of FD rates from: https://www.icicibank.com/personal-banking/deposits/fixed-deposit/fd-interest-rates
    """
    url = "https://www.icicibank.com/personal-banking/deposits/fixed-deposit/fd-interest-rates"
    live_content = await scrape_live(url)
    
    return {
        "bank": "ICICI Bank",
        "source": url,
        "content_fetched": live_content
    }