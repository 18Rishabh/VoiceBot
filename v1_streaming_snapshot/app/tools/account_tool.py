
"""
Example banking tool service.
"""

from app.core.logger import logger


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
            {"date": "2023-10-01", "description": "Grocery Store", "amount": -50.00},
            {"date": "2023-10-02", "description": "Salary", "amount": 2500.00},
            {"date": "2023-10-03", "description": "Electric Bill", "amount": -100.00}
        ]
    }

async def get_credit_limit(account_id: str):
    logger.info("Fetching credit limit")
    return {
        "account_id": account_id,
        "credit_limit": 150000.00,
        "available_credit": 54500.00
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
    logger.info("Fetching FD interest rates")
    return {
        "interest_rate": "6.5% for 1 year",
        "message": "The current fixed deposit interest rate is 6.5% for a 1-year tenure."
    }