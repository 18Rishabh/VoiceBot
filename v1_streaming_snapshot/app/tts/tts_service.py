
"""Text to speech service."""

def synthesize_speech(text: str):
    """
    Convert text to speech.

    Production implementation would call:
    - Google TTS
    - Sarvam TTS

    Args:
        text: response text

    Returns:
        str: placeholder audio path
    """
    return f"audio://{text}"
