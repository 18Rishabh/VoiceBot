
"""Conversation memory storage."""

memory_store = {}

def save_message(session_id, message):
    """Save message in memory."""
    memory_store.setdefault(session_id, []).append(message)


def get_history(session_id):
    """Retrieve conversation history."""
    return memory_store.get(session_id, [])
