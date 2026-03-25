"""
Streaming TTS using Sarvam.
"""

from app.tts.sarvam_tts import synthesize_speech
from app.core.logger import logger
import base64


async def speak_stream(text):

    logger.info("TTS: generating speech")

    audio_base64 = await synthesize_speech(text)

    if not audio_base64:
        return None

    audio_bytes = base64.b64decode(audio_base64)

    return audio_bytes