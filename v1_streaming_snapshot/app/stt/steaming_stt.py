"""
Streaming STT using Sarvam.
"""

from app.core.logger import logger
from app.stt.sarvam_stt import transcribe_audio
import tempfile
import wave


async def transcribe_stream(frames):

    logger.info("STT: processing audio chunk")

    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")

    with wave.open(temp_file.name, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)

        for frame in frames:
            wf.writeframes(frame)

    text = await transcribe_audio(temp_file.name)

    return text