from app.core.logger import logger
import random

async def get_nearest_branch(location: str):
    """
    Returns the nearest bank branch for a given location.
    """
    logger.info(f"Finding nearest branch to {location}")
    
    # Mock data
    branches = [
        {"name": "Downtown Branch", "address": "123 Main St", "distance": "1.2 km"},
        {"name": "Westside Hub", "address": "456 Oak Ave", "distance": "2.5 km"},
        {"name": "North Square", "address": "789 Pine Rd", "distance": "4.1 km"}
    ]
    
    branch = random.choice(branches)
    
    return {
        "search_location": location,
        "branch_name": branch["name"],
        "address": branch["address"],
        "distance": branch["distance"],
        "timings": "9:00 AM - 4:00 PM (Mon-Sat)"
    }

async def get_atm_status(location: str):
    """
    Checks the status and availability of the nearest ATM.
    """
    logger.info(f"Checking ATM status near {location}")
    
    return {
        "atm_id": f"ATM-{random.randint(1000, 9999)}",
        "status": random.choice(["Active", "Under Maintenance"]),
        "location": "Central Square Shopping Mall, Ground Floor",
        "cash_availability": "Available" if random.random() > 0.1 else "Low Cash"
    }

async def get_contact_support():
    """
    Returns customer care contact details.
    """
    logger.info("Providing support contact details")
    return {
        "customer_care_number": "1800-11-22-33",
        "email": "support@egligiblebank.com",
        "emergency_block_toll_free": "1800-44-55-66",
        "service_msg": "Our phone banking is active 24/7."
    }

async def get_locker_availability(branch_name: str = "Main Branch"):
    """
    Checks for safe locker availability.
    """
    logger.info(f"Checking locker availability for {branch_name}")
    
    available = random.choice([True, False])
    
    return {
        "branch": branch_name,
        "small_box": "Available" if available else "Waitlist (2 months)",
        "medium_box": "Available" if random.random() > 0.5 else "Booked",
        "large_box": "Sold Out"
    }
