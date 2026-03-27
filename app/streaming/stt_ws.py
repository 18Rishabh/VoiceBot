# import json
# import asyncio
# import numpy as np
# import base64
# from sarvamai import AsyncSarvamAI
# from app.core.logger import logger
# from app.core.config import settings

# class SarvamSTTWebSocket:
#     def __init__(self):
#         self.api_key = settings.SARVAM_API_KEY
#         self.client = AsyncSarvamAI(api_subscription_key=self.api_key)
#         self.ws = None
#         self._ctx = None
#         self.connected = False
#         self._recv_task = None
#         self.results_queue = asyncio.Queue()
#         self._speech_ended = False  # 🔥 Track END_SPEECH to mark transcripts as final

#     async def connect(self):
#         if self.connected:
#             return
        
#         try:
#             # Use SDK to connect
#             self._ctx = self.client.speech_to_text_streaming.connect(
#                 model=settings.SARVAM_STT_MODEL,
#                 mode="transcribe",
#                 language_code=settings.STT_LANGUAGE,
#                 high_vad_sensitivity=True,
#                 vad_signals=True,
#                 input_audio_codec="pcm_s16le" # Inform server we send PCM
#             )
#             self.ws = await self._ctx.__aenter__()
#             self.connected = True
            
#             # 🔥 Start background receiver
#             self._recv_task = asyncio.create_task(self._recv_loop())
            
#             print(f"✅ [DEBUG STT] Connected to Sarvam STT: {settings.SARVAM_STT_MODEL}", flush=True)
#             logger.info(f"📡 Sarvam STT SDK Connected | Model: {settings.SARVAM_STT_MODEL}")
#         except Exception as e:
#             print(f"❌ [DEBUG STT] Connection FAILED: {e}", flush=True)
#             logger.error(f"❌ Sarvam STT SDK Connection failed: {e}")
#             self.connected = False
#             raise

#     async def _recv_loop(self):
#         """Persistent background receiver to prevent dropped transcripts."""
#         print("📡 [DEBUG STT] Recv loop started", flush=True)
#         try:
#             while self.connected and self.ws:
#                 response = await self.ws.recv()
#                 if response:
#                     print(f"🎙️ [DEBUG STT] Got response: {str(response)[:80]}", flush=True)
#                     await self.results_queue.put(response)
#         except Exception as e:
#             print(f"❌ [DEBUG STT] Recv loop error: {e}", flush=True)
#             if self.connected:
#                 logger.error(f"❌ STT Recv Loop Error: {e}")
#         finally:
#             self.connected = False
#             print("❌ [DEBUG STT] Recv loop exited", flush=True)

#     async def send_audio(self, chunk: tuple[int, np.ndarray]):
#         """
#         Expects chunk as (sample_rate, audio_data)
#         """
#         if not self.connected:
#             await self.connect()

#         try:
#             data = chunk[1]
#             if len(data.shape) > 1:
#                 data = data.mean(axis=0) # mono

#             # Convert to int16 and then Base64 as SDK expects
#             audio_int16 = (data * 32767).astype(np.int16).tobytes()
#             b64_audio = base64.b64encode(audio_int16).decode("utf-8")
            
#             # Send to Sarvam for transcription
#             await self.ws.transcribe(
#                 audio=b64_audio, 
#                 encoding="audio/wav",
#                 sample_rate=16000
#             )
            
#             # -------------------------
#             # Drain Results Queue
#             # -------------------------
#             results = []
#             while not self.results_queue.empty():
#                 response = self.results_queue.get_nowait()
                
#                 resp_info = response.dict() if hasattr(response, "dict") else response
#                 res_type = resp_info.get("type")
#                 res_data = resp_info.get("data", {})

#                 if res_type == "data":
#                     transcript = res_data.get("transcript", "")
#                     is_final = res_data.get("is_final", False)
                    
#                     # 🔥 KEY FIX: Sarvam always returns is_final=False.
#                     # Use END_SPEECH event as the real "final" signal.
#                     if self._speech_ended and transcript:
#                         is_final = True
#                         self._speech_ended = False  # Reset for next utterance
#                         logger.info(f"✅ STT FINAL (END_SPEECH): {transcript}")
                    
#                     if transcript:
#                         logger.info(f"🎙️ STT Transcript: {transcript} (final={is_final})")
#                         results.append({
#                             "partial": transcript,
#                             "final": is_final
#                         })
#                 elif res_type == "events":
#                     signal = res_data.get("signal_type")
#                     if signal == "START_SPEECH":
#                         logger.info("🎙️ Sarvam SDK:: START_SPEECH detected")
#                         self._speech_ended = False  # Reset on new utterance
#                         results.append({"speech_started": True})
#                     elif signal == "END_SPEECH":
#                         logger.info("🎙️ Sarvam SDK:: END_SPEECH detected")
#                         self._speech_ended = True  # Flag for next transcript
#                         results.append({"speech_ended": True})
#                 elif res_type == "error":
#                     logger.error(f"❌ Sarvam STT SDK Error: {res_data}")

#             return results[0] if results else None
                
#         except Exception as e:
#             logger.error(f"STT SDK send error: {e}")
#             return None

#     async def reset(self):
#         """Reset the connection for a fresh transcript session."""
#         await self.close()
#         logger.info("🔄 STT session reset requested (SDK)")

#     async def close(self):
#         self.connected = False
#         if self._recv_task:
#             self._recv_task.cancel()
#         if self._ctx:
#             try:
#                 await self._ctx.__aexit__(None, None, None)
#             except Exception:
#                 pass
#             self.ws = None
#             self._ctx = None
#             self._recv_task = None


import asyncio
import numpy as np
import base64
from sarvamai import AsyncSarvamAI
from app.core.logger import logger
from app.core.config import settings


class SarvamSTTWebSocket:
    """
    V16 Stable STT
    - Persistent recv loop
    - Correct final detection (END_SPEECH)
    - No dropped transcripts
    - Low latency queue draining
    """

    def __init__(self):
        self.api_key = settings.SARVAM_API_KEY
        self.client = AsyncSarvamAI(api_subscription_key=self.api_key)

        self.ws = None
        self._ctx = None
        self.connected = False

        self._recv_task = None
        self.results_queue = asyncio.Queue()

        self._speech_ended = False
        self._speech_started = False

    async def connect(self):
        if self.connected:
            return

        try:
            self._ctx = self.client.speech_to_text_streaming.connect(
                model=settings.SARVAM_STT_MODEL,
                mode="transcribe",
                language_code=settings.STT_LANGUAGE,
                high_vad_sensitivity=True,
                vad_signals=True,
                input_audio_codec="pcm_s16le"
            )

            self.ws = await self._ctx.__aenter__()
            self.connected = True

            # ✅ Background receiver
            self._recv_task = asyncio.create_task(self._recv_loop())

            logger.info(f"📡 STT Connected | Model: {settings.SARVAM_STT_MODEL}")

        except Exception as e:
            logger.error(f"❌ STT Connection failed: {e}")
            self.connected = False
            raise

    async def _recv_loop(self):
        logger.debug("📡 STT recv loop started")

        try:
            while self.connected and self.ws:
                response = await self.ws.recv()

                if response:
                    await self.results_queue.put(response)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            if self.connected:
                logger.error(f"❌ STT recv error: {e}")
        finally:
            self.connected = False
            logger.debug("🛑 STT recv loop exited")

    async def send_audio(self, chunk: tuple[int, np.ndarray]):
        if not self.connected:
            await self.connect()

        try:
            sr, data = chunk

            # mono conversion
            if len(data.shape) > 1:
                data = data.mean(axis=0)

            # PCM encode
            pcm = (data * 32767).astype(np.int16).tobytes()
            b64_audio = base64.b64encode(pcm).decode("utf-8")

            # send audio
            await self.ws.transcribe(
                audio=b64_audio,
                encoding="audio/wav",
                sample_rate=16000
            )

            # -------------------------
            # DRAIN RESULTS
            # -------------------------
            result = None

            for _ in range(3):  # 🔥 small batch drain
                if self.results_queue.empty():
                    break

                response = self.results_queue.get_nowait()
                data = response.dict() if hasattr(response, "dict") else response

                typ = data.get("type")
                payload = data.get("data", {})

                # -------------------------
                # TRANSCRIPT
                # -------------------------
                if typ == "data":
                    transcript = payload.get("transcript", "")
                    is_final = payload.get("is_final", False)

                    # 🔥 FIX: use END_SPEECH as real final
                    if self._speech_ended and transcript:
                        is_final = True
                        self._speech_ended = False

                        logger.info(f"✅ FINAL: {transcript}")

                    if transcript:
                        result = result or {}
                        result.update({
                            "partial": transcript,
                            "final": is_final
                        })

                # -------------------------
                # EVENTS
                # -------------------------
                elif typ == "events":
                    signal = payload.get("signal_type")

                    if signal == "START_SPEECH":
                        self._speech_ended = False
                        self._speech_started = True
                        result = result or {}
                        result["speech_started"] = True
                        continue

                    elif signal == "END_SPEECH":
                        self._speech_ended = True
                        result = result or {}
                        result["speech_ended"] = True
                        continue

                # -------------------------
                # ERROR
                # -------------------------
                elif typ == "error":
                    logger.error(f"❌ STT Error: {payload}")

            return result

        except Exception as e:
            logger.error(f"❌ STT send error: {e}")
            return None

    async def reset(self):
        await self.close()
        logger.info("🔄 STT reset")

    async def close(self):
        self.connected = False

        if self._recv_task:
            self._recv_task.cancel()

        if self._ctx:
            try:
                await self._ctx.__aexit__(None, None, None)
            except:
                pass

        self.ws = None
        self._ctx = None
        self._recv_task = None

        logger.info("🛑 STT closed")
