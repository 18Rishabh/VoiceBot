
"""Speech-to-text service using Google or Sarvam APIs."""

def transcribe_audio(audio_input: str) -> str:
    """
    Convert audio to text.

    In production this would call:
    - Google Speech API
    - Sarvam Speech API

    Args:
        audio_input: simulated audio text

    Returns:
        str: transcript
    """
    return audio_input
