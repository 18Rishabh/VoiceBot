# import base64
# import asyncio
# from sarvamai import AsyncSarvamAI
# from app.core.logger import logger
# from app.core.config import settings

# class SarvamTTSWebSocket:
#     """
#     V14.0 Optimized Streaming TTS
#     - Ephemeral WS (parallel safe)
#     - Proper streaming recv loop
#     - Lower latency timeouts
#     """

#     def __init__(self):
#         self.client = AsyncSarvamAI(
#             api_subscription_key=settings.SARVAM_API_KEY
#         )

#     async def send_text(self, text: str):
#         if not any(c.isalnum() for c in text):
#             return

#         logger.debug(f"🏎️ TTS Request | {text[:40]}")

#         try:
#             async with self.client.text_to_speech_streaming.connect(
#                 send_completion_event=True
#             ) as ws:

#                 await ws.configure(
#                     target_language_code=settings.TTS_LANGUAGE,
#                     speaker="anushka",
#                     pace=settings.SARVAM_TTS_PACE,
#                     speech_sample_rate=16000,   # keep for now (safe)
#                     output_audio_codec="wav"   # Sarvam stable mode
#                 )

#                 await ws.convert(text=text)

#                 got_audio = False

#                 while True:
#                     timeout = 1.5 if got_audio else 10.0

#                     try:
#                         response = await asyncio.wait_for(
#                             ws.recv(),
#                             timeout=timeout
#                         )
#                     except asyncio.TimeoutError:
#                         if got_audio:
#                             logger.debug(f"✅ TTS done (timeout exit)")
#                         else:
#                             logger.warning(f"⚠️ No TTS audio received")
#                         break

#                     data = response.dict() if hasattr(response, "dict") else response
#                     typ = data.get("type")
#                     payload = data.get("data", {})

#                     if typ == "audio":
#                         audio_b64 = payload.get("audio")
#                         if audio_b64:
#                             got_audio = True
#                             yield base64.b64decode(audio_b64)

#                     elif typ == "done":
#                         break

#                     elif typ == "error":
#                         logger.error(f"❌ TTS Error: {payload}")
#                         break

#         except Exception as e:
#             logger.error(f"💥 TTS Error: {e}")


## agent not speak all words sometime (long input)
# import base64
# import asyncio
# from sarvamai import AsyncSarvamAI
# from app.core.logger import logger
# from app.core.config import settings


# class SarvamTTSWebSocket:
#     """
#     V16 Stable Streaming TTS
#     - True streaming generator
#     - Proper timeout handling
#     - WAV header stripping (first chunk only)
#     - Resilient to empty responses
#     """

#     def __init__(self):
#         self.client = AsyncSarvamAI(
#             api_subscription_key=settings.SARVAM_API_KEY
#         )

#     async def send_text(self, text: str):
#         # 🔥 Skip garbage inputs
#         if not text or not any(c.isalnum() for c in text):
#             return

#         logger.debug(f"🏎️ TTS Request | {text[:50]}")

#         try:
#             async with self.client.text_to_speech_streaming.connect(
#                 send_completion_event=True
#             ) as ws:

#                 await ws.configure(
#                     target_language_code=settings.TTS_LANGUAGE,
#                     speaker="anushka",
#                     pace=settings.SARVAM_TTS_PACE,
#                     speech_sample_rate=16000,
#                     output_audio_codec="wav"
#                 )

#                 await ws.convert(text=text)

#                 got_audio = False
#                 first_chunk = True

#                 while True:
#                     timeout = 2.0 if got_audio else 8.0  # 🔥 tuned

#                     # try:
#                     #     response = await asyncio.wait_for(
#                     #         ws.recv(),
#                     #         timeout=timeout
#                     #     )
#                     # except asyncio.TimeoutError:
#                     #     if got_audio:
#                     #         logger.debug("✅ TTS stream ended (timeout exit)")
#                     #     else:
#                     #         logger.warning(f"⚠️ No TTS audio received | '{text[:40]}'")
#                     #     break
#                     try:
#                         response = await asyncio.wait_for(ws.recv(), timeout=timeout)
#                     except asyncio.TimeoutError:
#                         if not got_audio:
#                             logger.warning(f"⚠️ TTS slow start, retrying... '{text[:30]}'")
#                             continue   # 🔥 WAIT MORE (IMPORTANT)
#                         else:
#                             logger.debug("✅ TTS stream ended")
#                             break

#                     data = response.dict() if hasattr(response, "dict") else response
#                     typ = data.get("type")
#                     payload = data.get("data", {})

#                     # -------------------------
#                     # AUDIO STREAM
#                     # -------------------------
#                     if typ == "audio":
#                         audio_b64 = payload.get("audio")

#                         if audio_b64:
#                             got_audio = True
#                             chunk = base64.b64decode(audio_b64)

#                             # ✅ Strip WAV header ONLY once
#                             if first_chunk and len(chunk) > 44:
#                                 chunk = chunk[44:]
#                                 first_chunk = False

#                             yield chunk

#                     # -------------------------
#                     # DONE EVENT
#                     # -------------------------
#                     elif typ == "done":
#                         break

#                     # -------------------------
#                     # ERROR
#                     # -------------------------
#                     elif typ == "error":
#                         logger.error(f"❌ TTS Error: {payload}")
#                         break

#         except Exception as e:
#             logger.error(f"💥 TTS Fatal Error: {e}")



import asyncio
import base64

from sarvamai import AsyncSarvamAI, AudioOutput, EventResponse
from app.core.logger import logger
from app.core.config import settings


class SarvamTTSWebSocket:
    """
    Sarvam Streaming TTS (docs-aligned)
    - Use bulbul:v3 / bulbul:v2
    - config first
    - await ws.convert(text)
    - await ws.flush()
    - async for message in ws
    """

    def __init__(self):
        self.client = AsyncSarvamAI(
            api_subscription_key=settings.SARVAM_API_KEY
        )

    def session(self, **kwargs):
        """Standardized session manager for RealtimeEngine."""
        return self.client.text_to_speech_streaming.connect(**kwargs)

    async def send_text(self, text: str):
        if not text or not any(c.isalnum() for c in text):
            return

        # Keep the model aligned with Sarvam docs for streaming TTS.
        # bulbul:v3 is supported; bulbul:v2 is also supported.
        model = getattr(settings, "SARVAM_TTS_MODEL", "bulbul:v3")
        speaker = getattr(settings, "SARVAM_TTS_SPEAKER", "shubh")
        target_language = getattr(settings, "TTS_LANGUAGE", "en-IN")
        if model not in ("bulbul:v2", "bulbul:v3"):
            logger.warning(f"⚠️ Invalid TTS model '{model}', falling back to bulbul:v3")
            model = "bulbul:v3"

        max_retries = 2

        for attempt in range(1, max_retries + 1):
            got_audio = False

            try:
                async with self.client.text_to_speech_streaming.connect(
                    model=model,
                    send_completion_event=True,
                ) as ws:
                    logger.info(f"🟢 TTS Session Connected | Model: {model} | Speaker: ritu")
                    
                    # Aligned with Snippet #3 from Sarvam Docs
                    await ws.configure(
                        target_language_code=target_language,
                        speaker="ritu", # Lowercase ID for API
                        pace=1.0,
                        output_audio_codec="wav", # Force WAV for header stripping logic
                        speech_sample_rate=24000,  # High fidelity
                        # enable_preprocessing=True
                    )

                    await ws.convert(text)
                    logger.info(f"✅ Text sent (positional): {text[:30]}...")

                    # Flush as seen in Snippet #3
                    try:
                        await ws.flush()
                    except:
                        pass

                    first_session_chunk = True
                    leftover = b""
                    async for message in ws:
                        # UPGRADED LOGGING
                        # logger.info(f"🔍 TTS Received message type: {type(message)}")
                        
                        is_audio = isinstance(message, AudioOutput) or (hasattr(message, "data") and hasattr(message.data, "audio"))
                        is_event = isinstance(message, EventResponse) or (hasattr(message, "data") and hasattr(message.data, "event_type"))
                        from sarvamai.types import ErrorResponse
                        is_error = isinstance(message, ErrorResponse) or "error" in type(message).__name__.lower()

                        if is_audio:
                            audio_b64 = message.data.audio
                            if audio_b64:
                                raw_chunk = base64.b64decode(audio_b64)
                                chunk = leftover + raw_chunk
                                
                                # STRIP WAV HEADER (Only if it exists in the raw chunk start)
                                if chunk.startswith(b'RIFF') and len(chunk) > 44:
                                    logger.info("✂️ Stripping 44-byte WAV header")
                                    chunk = chunk[44:]
                                
                                # ALIGNMENT: Save odd byte for next chunk
                                if len(chunk) % 2 != 0:
                                    leftover = chunk[-1:]
                                    chunk = chunk[:-1]
                                else:
                                    leftover = b""
                                
                                if chunk:
                                        first_session_chunk = False
                                        got_audio = True
                                        yield chunk

                        
                        elif is_event:
                            if message.data.event_type == "final":
                                logger.info("✅ TTS Session Finalized (Final Event Received)")
                                break

                        elif is_error:
                            err_msg = getattr(message, "data", message)
                            logger.error(f"❌ TTS API Error received: {err_msg}")
                            break

                        
                        # Fallback for dictionary-like objects
                        else:
                            try:
                                msg_dict = message.dict() if hasattr(message, "dict") else message
                                msg_type = msg_dict.get("type", "")
                                
                                if msg_type == "audio" or "audio" in msg_dict.get("data", {}):
                                    audio_b64 = msg_dict.get("data", {}).get("audio")
                                    if audio_b64:
                                        chunk = base64.b64decode(audio_b64)
                                        got_audio = True
                                        yield chunk
                                
                                elif msg_type == "done" or (msg_dict.get("data", {}).get("event_type") == "final"):
                                    logger.info("✅ TTS Session Done (via dict fallback)")
                                    break
                            except Exception as decode_err:
                                logger.debug(f"Could not decode message as dict: {decode_err}")



                    if got_audio:
                        return

                    logger.warning(f"⚠️ TTS attempt {attempt} failed (no audio) | '{text[:40]}'")

            except Exception as e:
                logger.error(f"💥 TTS Error attempt {attempt}: {type(e).__name__}: {e}")

        logger.warning(f"⚠️ FINAL TTS FAILURE | '{text[:40]}'")