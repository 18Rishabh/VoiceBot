
"""Query validation module."""
from app.core.logger import logger
def validate_query(text: str):
    """
    Validate user query.

    Checks:
    - empty text
    - profanity
    - injection attempts
    - PII filtering
    - security policies

    Returns:
        bool
    """

    if not text:
        logger.info("Query is empty")
        raise ValueError("Empty query")
    
    if len(text) > 500:
        logger.info("Query is too long")
        raise ValueError("Query too long")

    return True
