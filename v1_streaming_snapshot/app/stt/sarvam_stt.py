"""
Sarvam Speech-to-Text service.

Loads API key from environment variables
and provides transcription functionality.
"""

import os
import tempfile
import soundfile as sf
import numpy as np
from dotenv import load_dotenv
from sarvamai import SarvamAI
from app.core.logger import logger
from app.core.config import settings
from app.stt.provider import ProviderSTT

# --------------------------------------------------
# Load environment variables
# --------------------------------------------------
class SarvamSTT(ProviderSTT):
    def __init__(self):
        self.client = None
        self.default_language=settings.DEFAULT_LANGUAGE
        self.default_model=None
        sarvam_key = settings.SARVAM_API_KEY
        if not sarvam_key:
            raise ValueError("SARVAM_API_KEY not found in environment variables")
        self.model = SarvamAI(
            api_subscription_key=sarvam_key
        )
        self.initialized=False

    def initialize(self) -> None:
        
        self.initialized=True

    def speech_to_text(self,audio: tuple[int, np.ndarray],
    model_id: str = None,
    language_code: str = None,**kwargs) -> str:

        """
        Convert speech audio into text using Sarvam STT.

        Args:
            audio: tuple of (sample_rate, audio_data)
            model_id: model id to use for transcription
            language_code: language code for transcription
            **kwargs: additional arguments for transcription

            STT (Streaming): The input audio must be sent as a
            base64-encoded string (PCM/WAV data encoded in base64).
            Supported File Formats:
                .wav (recommended at 16kHz)
                .mp3 (recommended at 16kHz)
            mode: Output format mode (only for saaras:v3). Options: transcribe (default), translate, verbatim, translit, codemix.
            with_diarization: Boolean flag for speaker identification (beta feature).
            with_timestamps: Boolean flag indicating if timestamps should be included in the output (True or False).

        Returns:
            Transcribed text string
        """
        if not self.initialized:
            self.initialize()
        try:
            # Ignore tiny audio chunks (less than 100ms) that are just noise/silence
            audio_data = audio[1]
            total_samples = audio_data.shape[-1] if hasattr(audio_data, 'shape') else len(audio_data)
            
            if total_samples < audio[0] * 0.1:
                return ""

            temp_fd, temp_path = tempfile.mkstemp(suffix=".wav")
            os.close(temp_fd) # Close it so soundfile can independently open it
            
            # FastRTC gives audio array with shape (1, samples), but soundfile expects (samples, channels) or (samples,)
            sf.write(temp_path, audio_data.squeeze(), audio[0])

            try:
                with open(temp_path, "rb") as audio_file:
                    response = self.model.speech_to_text.transcribe(
                        file=audio_file,
                        language_code=language_code or "hi-IN",
                        model="saaras:v3",
                        mode="transcribe"
                    )
                
                transcript = response.transcript
                logger.info(f"STT result: {transcript}")
                return transcript
            finally:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
    
        except Exception as e:
            logger.error(f"Sarvam STT error: {e}")
            return ""
        
        


        # --------------------------------------------------
        # STT Service
        # --------------------------------------------------

        # async def transcribe_audio(audio_file_path: str) -> str:
            """
            # Convert speech audio into text using Sarvam STT.

            # Args:
            #     audio_file_path: path to audio file

            # Returns:
            #     Transcribed text string
            # """

            # try:

            #     logger.info("Starting Sarvam STT transcription")

            #     with open(audio_file_path, "rb") as audio_file:
            #         import asyncio
            #         """
            #         # Use asyncio.to_thread to run the transcribe method in a separate thread
            #         # This allows the main thread to continue processing while the transcribe method runs in the background 

            #         Since using async FastAPI, the Sarvam SDK call is blocking.
            #         Use await asyncio.to_thread, This prevents blocking the event loop.
            #         """
            #         response = await asyncio.to_thread(self.model.speech_to_text.transcribe,
            #             file=audio_file,
            #             language_code="unknown"
            #         )

            #     # transcript = response.get("text", "")
            #     logger.info(f"STT response: {response}")
            #     transcript = response.transcript

            #     logger.info(f"STT result: {transcript}")

            #     return transcript

            # except Exception as e:

            #     logger.error(f"Sarvam STT error: {str(e)}")

            #     raise