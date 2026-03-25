from app.core.logger import logger
import random

async def get_market_indices():
    """
    Returns current prices for major stock indices.
    """
    logger.info("Fetching major market indices")
    return {
        "NIFTY_50": "24,567.80 (+0.45%)",
        "SENSEX": "81,234.12 (+0.52%)",
        "BANK_NIFTY": "52,456.90 (+0.32%)",
        "GOLD_10G_24K": "72,500 (+0.12%)"
    }

async def get_stock_quote(symbol: str):
    """
    Returns the current stock price for a given symbol.
    """
    logger.info(f"Fetching stock quote for {symbol}")
    
    # Mock data for some common symbols
    mock_data = {
        "RELIANCE": {"price": "2,980.45", "change": "+1.2%"},
        "TCS": {"price": "4,120.90", "change": "-0.4%"},
        "HDFCBANK": {"price": "1,650.12", "change": "+0.8%"},
        "INFY": {"price": "1,550.55", "change": "+0.2%"},
    }
    
    data = mock_data.get(symbol.upper(), {"price": str(random.randint(100, 5000)), "change": "+/- 0.5%"})
    
    return {
        "symbol": symbol.upper(),
        "current_price": data["price"],
        "day_change": data["change"],
        "currency": "INR"
    }

async def calculate_sip_returns(monthly_investment: float, tenure_years: int, expected_return: float = 12.0):
    """
    Calculates the maturity value of a SIP (Systematic Investment Plan).
    expected_return: annual return in percentage.
    """
    logger.info(f"Calculating SIP returns for {monthly_investment} over {tenure_years} years @{expected_return}%")
    
    n = tenure_years * 12
    i = (expected_return / 100) / 12
    
    maturity_value = monthly_investment * (((1 + i)**n - 1) / i) * (1 + i)
    total_invested = monthly_investment * n
    total_gain = maturity_value - total_invested
    
    return {
        "monthly_sip": monthly_investment,
        "tenure_years": tenure_years,
        "total_invested": round(total_invested, 2),
        "total_gain": round(total_gain, 2),
        "maturity_value": round(maturity_value, 2),
        "message": f"At {expected_return}% annual return, your investment will grow to {round(maturity_value, 2)}."
    }

async def get_ipo_updates():
    """
    Returns a list of upcoming IPOs.
    """
    logger.info("Fetching IPO updates")
    return {
        "upcoming_ipos": [
            {"name": "TechCore Solutions", "date": "25th March 2026", "price_band": "450-480"},
            {"name": "GreenEdge Energy", "date": "28th March 2026", "price_band": "120-130"},
            {"name": "FutureRetail Ltd", "date": "TBD", "price_band": "560-590"}
        ],
        "message": "Subscribe through Net Banking for seamless application."
    }
