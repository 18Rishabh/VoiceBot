from app.core.logger import logger
import random
import asyncio
from concurrent.futures import ThreadPoolExecutor
from app.tools.scraper_utils import get_clean_content

executor = ThreadPoolExecutor(max_workers=3)

def _scrape_url_sync(url: str) -> str:
    """Synchronous helper fallback using requests."""
    try:
        logger.info(f"🕸️ Data Fetch Happening (Fallback) | URL: {url}")
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, 'lxml')
        for tag in soup(['script', 'style', 'header', 'footer', 'nav', 'form']):
            tag.decompose()
        return '\n'.join(line.strip() for line in soup.get_text(separator='\n').splitlines() if line.strip())[:5000]
    except Exception as e:
        return f"Scraper error: {e}"

async def scrape_icici_live(url: str) -> str:
    """Entry point for scraping. Tries Jina (hosted) then Playwright (local)."""
    return await get_clean_content(url, local_fallback_func=_scrape_icici_playwright)

async def _scrape_icici_playwright(url: str) -> str:
    """Async scraper using Playwright as a local emergency fallback."""
    try:
        from playwright.async_api import async_playwright
        logger.info(f"🌐 Dynamic Scraping (Local Fallback): {url}")
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=20000)
            rendered_content = await page.content()
            await browser.close()
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(rendered_content, 'html.parser')
            for tag in soup(['script', 'style', 'header', 'footer', 'nav', 'form']):
                tag.decompose()
            
            clean_text = soup.get_text(separator='\n')
            lines = (line.strip() for line in clean_text.splitlines() if line.strip())
            return '\n'.join(lines)[:5000]
    except Exception as e:
        logger.error(f"❌ Playwright fallback failed: {e}")
        return "Error: Could not retrieve data locally."

async def check_loan_eligibility(account_id: str, loan_type: str = "personal"):
    """
    Checks if the user is eligible for a specific type of loan.
    Types: personal, home, car, education.
    """
    logger.info(f"Checking {loan_type} loan eligibility for {account_id}")
    
    # Simulating eligibility logic
    score = random.randint(300, 900)
    eligible = score > 650
    amount = random.randint(50000, 5000000) if eligible else 0
    
    return {
        "account_id": account_id,
        "loan_type": loan_type,
        "eligible": eligible,
        "max_amount": amount,
        "credit_score": score,
        "message": "You are eligible for a pre-approved loan." if eligible else "Sorry, your credit score is too low for a loan at this time."
    }

async def get_loan_interest_rates():
    """
    Returns current interest rates for various loan products.
    """
    logger.info("Fetching current loan interest rates")
    return {
        "personal_loan": "10.5% - 14.0%",
        "home_loan": "8.5% - 9.0%",
        "car_loan": "9.2% - 11.0%",
        "education_loan": "7.5% - 10.0%",
        "message": "Note: Rates are indicative and subject to change based on credit profile."
    }

async def calculate_loan_emi(amount: float, tenure_months: int, rate: float = 10.5):
    """
    Calculates the Monthly Installment (EMI) for a loan.
    rate: annual interest rate in percent.
    """
    logger.info(f"Calculating EMI for {amount} over {tenure_months} months at {rate}%")
    
    r = (rate / 12) / 100
    emi = (amount * r * (1 + r)**tenure_months) / ((1 + r)**tenure_months - 1)
    
    total_payment = emi * tenure_months
    total_interest = total_payment - amount
    
    return {
        "loan_amount": amount,
        "tenure_months": tenure_months,
        "annual_rate": f"{rate}%",
        "monthly_emi": round(emi, 2),
        "total_interest": round(total_interest, 2),
        "total_payment": round(total_payment, 2)
    }

async def apply_for_loan(account_id: str, amount: float, loan_type: str):
    """
    Simulates a loan application process.
    """
    logger.info(f"Processing loan application for {account_id}: {amount} ({loan_type})")
    
    application_id = f"LN-{random.randint(100000, 999999)}"
    
    return {
        "application_id": application_id,
        "status": "Pending Verification",
        "message": f"Your {loan_type} loan application for {amount} has been received. Our executive will call you within 24 hours for document verification."
    }

async def get_icici_loan_info():
    """
    Real-time scraping from ICICI Bank's official site.
    Grounded from: https://www.icicibank.com/personal-banking/loans
    """
    url = "https://www.icicibank.com/personal-banking/loans"
    live_content = await scrape_icici_live(url)
    
    return {
        "source": url,
        "content_fetched": live_content,
        "summary": "Fetching latest eligibility, docs, fees, and government benefits."
    }

async def get_icici_loan_benefits():
    """
    Real-time scraping of advantages from: https://www.icicibank.com/personal-banking/loans
    """
    url = "https://www.icicibank.com/personal-banking/loans"
    live_content = await scrape_icici_live(url)
    
    return {
        "title": "Why get a loan from ICICI Bank?",
        "source": url,
        "content_fetched": live_content
    }

async def get_icici_kcc_info():
    """
    Real-time scraping of KCC info from: https://www.icicibank.com/personal-banking/loans/kisan-credit-card
    """
    url = "https://www.icicibank.com/personal-banking/loans/kisan-credit-card"
    live_content = await scrape_icici_live(url)
    
    return {
        "product_name": "ICICI Bank Kisan Credit Card (KCC)",
        "source": url,
        "content_fetched": live_content
    }

async def get_all_loan_categories():
    """
    Real-time scraping of all categories from: https://www.icicibank.com/personal-banking/loans
    """
    url = "https://www.icicibank.com/personal-banking/loans"
    live_content = await scrape_icici_live(url)
    
    return {
        "title": "Comprehensive Loan Products – ICICI Bank",
        "source": url,
        "content_fetched": live_content
    }

async def get_online_pl_advantages():
    """
    Real-time scraping of online advantages from the official blog.
    """
    url = "https://www.icicibank.com/personal-banking/blogs/loan/personal-loan/advantages-applying-pl-online"
    live_content = await scrape_icici_live(url)
    
    return {
        "title": "Advantages of Applying for Personal Loan Online",
        "source": url,
        "content_fetched": live_content
    }

async def universal_bank_search(query: str):
    """
    Intelligent universal search for any ICICI banking product or topic.
    Uses the query to determine the best URL and scrapes it.
    """
    logger.info(f"🔍 Universal Search | Query: {query}")
    
    # 📝 Keyword-to-URL Mapping for common hubs
    # This helps the scraper start at the most relevant high-level page
    hubs = {
        "loan": "https://www.icicibank.com/personal-banking/loans",
        "deposit": "https://www.icicibank.com/personal-banking/deposits",
        "card": "https://www.icicibank.com/personal-banking/cards",
        "account": "https://www.icicibank.com/personal-banking/accounts",
        "investment": "https://www.icicibank.com/personal-banking/investments",
        "nri": "https://www.icicibank.com/nri-banking",
        "business": "https://www.icicibank.com/business-banking",
    }
    
    selected_url = hubs["loan"] # Default to loans as it's the most common query
    query_lower = query.lower()
    for key, url in hubs.items():
        if key in query_lower:
            selected_url = url
            break
            
    live_content = await scrape_icici_live(selected_url)
    
    return {
        "topic": query,
        "source": selected_url,
        "content_fetched": live_content,
        "message": f"I've fetched the latest official details about {query} from our {selected_url} portal."
    }