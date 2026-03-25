from app.core.logger import logger


async def get_account_balance(account_id: str):
    """
    Simulated banking API.
    """

    logger.info("Fetching Egligible loan amount")

    return {
        "account_id": account_id,
        "loan_amount": "60,000"
    }