from app.core.logger import logger
import random

async def get_due_bills(account_id: str):
    """
    Returns a list of current utility bills due for the account.
    """
    logger.info(f"Checking due bills for account holder {account_id}")
    
    bills = [
        {"type": "Electricity", "provider": "PowerGrid", "due_date": "25th March 2026", "amount": 1450.00},
        {"type": "Water", "provider": "Municipal Board", "due_date": "22nd March 2026", "amount": 320.00},
        {"type": "Internet", "provider": "FastNet", "due_date": "30th March 2026", "amount": 999.00}
    ]
    
    return {
        "account_id": account_id,
        "due_bills": bills,
        "total_due": sum(b["amount"] for b in bills)
    }

async def pay_utility_bill(account_id: str, bill_type: str, amount: float):
    """
    Simulates a bill payment from the account.
    """
    logger.info(f"Paying {bill_type} bill for {account_id}: {amount}")
    
    ref_id = f"PAY-{random.randint(100000, 999999)}"
    
    return {
        "transaction_ref": ref_id,
        "status": "Success",
        "bill_type": bill_type,
        "amount_paid": amount,
        "message": f"Successfully paid {bill_type} bill of {amount}. Receipt sent to your email."
    }

async def recharge_prepaid_mobile(account_id: str, mobile_number: str, recharge_plan: str):
    """
    Handles mobile recharges.
    """
    logger.info(f"Recharging mobile {mobile_number} for {recharge_plan}")
    
    return {
        "mobile_number": mobile_number,
        "plan": recharge_plan,
        "status": "Recharge Successful",
        "validity": "28 Days",
        "data_limit": "2GB/Day"
    }
