"""
Text-to-Speech service using Sarvam AI.
"""

from sarvamai import SarvamAI
from app.core.config import settings
from app.core.logger import logger


sarvam_client = SarvamAI(
    api_subscription_key=settings.SARVAM_API_KEY
)


async def synthesize_speech(text: str) -> bytes:
    """
    Convert text to speech using Sarvam.

    Args:
        text: response text

    Returns:
        audio bytes
    """

    try:

        logger.info("Generating TTS audio")

        response = sarvam_client.text_to_speech.convert(
            text=text,
            speaker="anushka",
            target_language_code="en-IN"
        )

        import base64
        audio_b64 = response.audios[0]
        audio_bytes = base64.b64decode(audio_b64)

        return audio_bytes

    except Exception as e:

        logger.error(f"TTS failed: {e}")

        raise