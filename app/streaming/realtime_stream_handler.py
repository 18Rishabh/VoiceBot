#version 20 march till 11am
# import io
# import asyncio
# import numpy as np
# import webrtcvad
# from app.core.logger import logger
# from app.streaming.stt_ws import SarvamSTTWebSocket
# from app.streaming.tts_ws import SarvamTTSWebSocket
# from app.agent.orchestrator import run_agent_stream
# from app.core.config import settings


# class RealtimeEngine:
#     def __init__(self):
#         self.stt = SarvamSTTWebSocket()
#         self.tts = SarvamTTSWebSocket()
#         self.vad = webrtcvad.Vad(2)

#         self.input_queue = asyncio.Queue(maxsize=400)
#         self.audio_out_queue = asyncio.Queue(maxsize=200)

#         self.current_tasks = []
#         self.bot_speaking = False
#         self.history = []
#         self.lock = asyncio.Lock()
#         self.is_running = False
#         self._chunk_count = 0

#         # ✅ NEW: control + state
#         self.tts_started = False
#         self.tts_semaphore = asyncio.Semaphore(2)

#     async def start(self):
#         async with self.lock:
#             if self.is_running:
#                 return self
#             self.is_running = True

#         logger.info("🚀 Realtime Engine (V15 ULL) | Starting")

#         try:
#             await asyncio.wait_for(self.stt.connect(), timeout=10.0)
#             logger.info("✅ STT Connected")
#         except Exception as e:
#             logger.error(f"❌ STT Connection Failed: {e}")
#             self.is_running = False
#             return self

#         asyncio.create_task(self.pre_warm())
#         self.listen_task = asyncio.create_task(self.listen_loop())
#         return self

#     async def pre_warm(self):
#         try:
#             async for _ in run_agent_stream("hi", []): break
#             async for _ in self.tts.send_text("hello"): break
#             logger.info("🔥 Pre-warmed")
#         except:
#             pass

#     async def listen_loop(self):
#         partial_text = ""
#         llm_started = False

#         try:
#             while self.is_running:
#                 chunk = await self.input_queue.get()
#                 if chunk is None:
#                     break

#                 sample_rate, data = chunk

#                 self._chunk_count += 1
#                 if self._chunk_count % 100 == 0:
#                     logger.info("🎙️ Audio flowing")

#                 # -------------------------
#                 # VAD + BARGE-IN
#                 # -------------------------
#                 pcm_16 = (data * 32767).astype(np.int16)
#                 frame_size = int(sample_rate * 0.02)

#                 if len(pcm_16) >= frame_size:
#                     frame = pcm_16[-frame_size:].tobytes()
#                     try:
#                         is_speech = self.vad.is_speech(frame, sample_rate)
#                     except:
#                         is_speech = False

#                     if (
#                         is_speech
#                         and self.bot_speaking
#                         and getattr(self, "tts_started", False)
#                         and getattr(self, "_playing_audio", False)   # ✅ FIX (reliable)
#                     ):
#                         self._vad_barge_in_count = getattr(self, "_vad_barge_in_count", 0) + 1
#                         if self._vad_barge_in_count >= 10:
#                             logger.info("⚡ BARGE-IN (Validated)")
#                             await self.cancel_all()
#                             self.bot_speaking = False
#                             self._vad_barge_in_count = 0
#                     else:
#                         self._vad_barge_in_count = 0

#                 # -------------------------
#                 # STT
#                 # -------------------------
#                 try:
#                     stt_result = await asyncio.wait_for(
#                         self.stt.send_audio(chunk),
#                         timeout=0.4
#                     )
#                 except asyncio.TimeoutError:
#                     continue

#                 if not stt_result:
#                     continue

#                 # if stt_result.get("speech_started") and self.bot_speaking:
#                 #     await self.cancel_all()
#                 #     self.bot_speaking = False

#                 # -------------------------
#                 # EARLY TRIGGER
#                 # -------------------------
#                 if stt_result.get("partial"):
#                     new_partial = stt_result["partial"]
#                     if new_partial != partial_text:
#                         partial_text = new_partial

#                         words = partial_text.split()
#                         has_pause = partial_text.endswith((".", "?", "!"))

#                         if (len(words) >= 3 or has_pause) and not llm_started:
#                             logger.info(f"⚡ TRIGGER: {partial_text}")

#                             async with self.lock:
#                                 self.history.append([partial_text, "🤔 Thinking..."])
#                                 await self.push_chat_event()

#                             task = asyncio.create_task(self.process_llm_tts(partial_text))
#                             self.current_tasks.append(task)
#                             task.add_done_callback(self._cleanup_task)

#                             llm_started = True

#                 # -------------------------
#                 # FINAL
#                 # -------------------------
#                 if stt_result.get("final"):
#                     final_text = stt_result.get("partial", partial_text)

#                     if not any(t for t in self.current_tasks):
#                         async with self.lock:
#                             self.history.append([final_text, "🤔 Thinking..."])
#                             await self.push_chat_event()

#                         task = asyncio.create_task(self.process_llm_tts(final_text))
#                         self.current_tasks.append(task)
#                         task.add_done_callback(self._cleanup_task)

#                     partial_text = ""
#                     llm_started = False

#                     # ❌ REMOVED aggressive reset (important)
#                     # await self.stt.reset()

#         except Exception as e:
#             logger.error(f"❌ listen_loop error: {e}")
#         finally:
#             logger.info("🛑 listen_loop stopped")

#     # -------------------------
#     # LLM + TTS
#     # -------------------------
#     async def process_llm_tts(self, text):
#         logger.info("🏈 Pipeline Start")

#         try:
#             self.bot_speaking = True
#             self.tts_started = False   # ✅ RESET

#             full_response = ""
#             tts_buffer = ""
#             slots = []

#             async for token in run_agent_stream(text, history=self.history[:-1]):
#                 full_response += token
#                 tts_buffer += token

#                 words = len(tts_buffer.split())
#                 is_end = token.endswith((".", "!", "?")) and words >= 3
#                 is_big = words >= 5

#                 if is_end or is_big:
#                     clean = tts_buffer.strip()

#                     # ✅ FIX: avoid garbage TTS
#                     if not any(c.isalnum() for c in clean):
#                         tts_buffer = ""
#                         continue

#                     if len(clean) > 5:
#                         slot = asyncio.Queue(maxsize=10)
#                         slots.append(slot)

#                         task = asyncio.create_task(self._tts_to_slot(clean, slot))
#                         self.current_tasks.append(task)
#                         task.add_done_callback(self._cleanup_task)

#                     tts_buffer = ""

#             # flush
#             if tts_buffer.strip():
#                 slot = asyncio.Queue(maxsize=10)
#                 slots.append(slot)
#                 task = asyncio.create_task(self._tts_to_slot(tts_buffer.strip(), slot))
#                 self.current_tasks.append(task)
#                 task.add_done_callback(self._cleanup_task)

#             # UI update
#             async with self.lock:
#                 if self.history and self.history[-1][1] == "🤔 Thinking...":
#                     self.history[-1][1] = full_response
#                 await self.push_chat_event()

#             # SEQUENCER
#             for slot in slots:
#                 while True:
#                     item = await slot.get()
#                     if item is None:
#                         break
#                     await self.safe_put(item)

#         finally:
#             self.bot_speaking = False
#             self.tts_started = False   # ✅ FIX

#     # async def _tts_to_slot(self, text, slot):
#     #     t0 = asyncio.get_event_loop().time()
#     #     first_chunk = True
#     #     chunk_count = 0

#     #     try:
#     #         async with self.tts_semaphore:

#     #             async for chunk in asyncio.wait_for(self.tts.send_text(text), timeout=5):

#     #                 if not self.is_running:
#     #                     return

#     #                 if not chunk:
#     #                     continue

#     #                 if first_chunk:
#     #                     latency = (asyncio.get_event_loop().time() - t0) * 1000
#     #                     logger.info(f"⏱️ TTS First Chunk: {latency:.0f}ms | size={len(chunk)} | '{text[:20]}...'")

#     #                     self.tts_started = True

#     #                     if len(chunk) > 44:
#     #                         chunk = chunk[44:]

#     #                     first_chunk = False

#     #                 try:
#     #                     audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0
#     #                 except Exception as e:
#     #                     logger.warning(f"⚠️ Audio decode failed: {e}")
#     #                     continue

#     #                 if audio.size == 0:
#     #                     continue

#     #                 # ✅ SPLIT INTO STREAM FRAMES
#     #                 frame_size = 3200
#     #                 for i in range(0, len(audio), frame_size):
#     #                     frame = audio[i:i+frame_size]

#     #                     try:
#     #                         slot.put_nowait((16000, frame))
#     #                     except asyncio.QueueFull:
#     #                         try:
#     #                             _ = slot.get_nowait()
#     #                         except:
#     #                             pass
#     #                         try:
#     #                             slot.put_nowait((16000, frame))
#     #                         except:
#     #                             pass

#     #                     chunk_count += 1

#     #     except asyncio.CancelledError:
#     #         logger.info("🚫 TTS task cancelled")
#     #         return

#     #     except Exception as e:
#     #         logger.error(f"❌ TTS Slot Error: {type(e).__name__}: {e}")

#     #     finally:
#     #         try:
#     #             await slot.put(None)
#     #         except:
#     #             pass

#     #         if chunk_count > 0:
#     #             logger.info(f"🔊 TTS Done | {chunk_count} frames | '{text[:20]}...'")
#     #         else:
#     #             logger.warning(f"⚠️ TTS ZERO chunks | '{text[:40]}'")
#     async def _tts_to_slot(self, text, slot):
#         t0 = asyncio.get_event_loop().time()
#         first_chunk = True
#         chunk_count = 0

#         try:
#             async with self.tts_semaphore:

#                 gen = self.tts.send_text(text)

#                 while True:
#                     try:
#                         chunk = await asyncio.wait_for(gen.__anext__(), timeout=5)
#                     except StopAsyncIteration:
#                         break
#                     except asyncio.TimeoutError:
#                         logger.warning(f"⏱️ TTS timeout for: '{text[:30]}'")
#                         break

#                     if not self.is_running:
#                         return

#                     if not chunk:
#                         continue

#                     # ✅ FIRST CHUNK LATENCY
#                     if first_chunk:
#                         latency = (asyncio.get_event_loop().time() - t0) * 1000
#                         logger.info(
#                             f"⏱️ TTS First Chunk: {latency:.0f}ms | size={len(chunk)} | '{text[:20]}...'"
#                         )

#                         self.tts_started = True
#                         self._playing_audio = True 
#                         if len(chunk) > 44:
#                             chunk = chunk[44:]

#                         first_chunk = False

#                     # ✅ decode
#                     try:
#                         audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0
#                     except Exception as e:
#                         logger.warning(f"⚠️ Audio decode failed: {e}")
#                         continue

#                     if audio.size == 0:
#                         continue

#                     # ✅ STREAM FRAMES (CRITICAL for smooth playback)
#                     frame_size = 3200
#                     for i in range(0, len(audio), frame_size):
#                         frame = audio[i:i+frame_size]

#                         try:
#                             slot.put_nowait((16000, frame))
#                         except asyncio.QueueFull:
#                             try:
#                                 _ = slot.get_nowait()
#                             except:
#                                 pass
#                             try:
#                                 slot.put_nowait((16000, frame))
#                             except:
#                                 pass

#                         chunk_count += 1

#             if chunk_count > 0:
#                 logger.info(f"🔊 TTS Done | {chunk_count} frames | '{text[:20]}...'")
#             else:
#                 logger.warning(f"⚠️ TTS ZERO chunks | '{text[:40]}'")

#         except asyncio.CancelledError:
#             logger.info("🚫 TTS task cancelled")
#             return

#         except Exception as e:
#             logger.error(f"❌ TTS Slot Error: {type(e).__name__}: {e}")

#         finally:
#             try:
#                 await slot.put(None)
#                 self._playing_audio = False
#             except:
#                 pass

#     async def safe_put(self, item):
#         try:
#             self.audio_out_queue.put_nowait(item)
#         except asyncio.QueueFull:
#             logger.warning("⚠️ Dropping audio (backpressure)")

#     async def push_chat_event(self):
#         await self.safe_put({
#             "type": "chat",
#             "history": self.history.copy()
#         })

#     def _cleanup_task(self, task):
#         if task in self.current_tasks:
#             self.current_tasks.remove(task)

#     async def cancel_all(self):
#         for t in self.current_tasks:
#             t.cancel()
#         self.current_tasks.clear()

#     async def close(self):
#         async with self.lock:
#             if not self.is_running:
#                 return
#             self.is_running = False
#         await self.stt.close()
#         logger.info("🛑 Engine closed")


#between 11:37 to 12:52
# import io
# import asyncio
# import numpy as np
# import webrtcvad
# from app.core.logger import logger
# from app.streaming.stt_ws import SarvamSTTWebSocket
# from app.streaming.tts_ws import SarvamTTSWebSocket
# from app.agent.orchestrator import run_agent_stream
# from app.core.config import settings

  
# def clean_tts_text(text: str) -> str:
#     import re
#     text = re.sub(r"\*\*.*?\*\*", "", text)
#     text = re.sub(r"[₹$€£]", " rupees ", text)

#     # FIX duplicate chars
#     text = re.sub(r"(.)\1{2,}", r"\1", text)

#     # FIX broken words
#     text = text.replace(" I m ", " I'm ")
#     text = text.replace(" t ", "t")

#     text = re.sub(r"[^\w\s.,!?]", " ", text)
#     text = re.sub(r"\s+", " ", text).strip()

#     return text

# class RealtimeEngine:
    # def __init__(self):
    #     self.stt = SarvamSTTWebSocket()
    #     self.tts = SarvamTTSWebSocket()
    #     self.vad = webrtcvad.Vad(2)

    #     self.input_queue = asyncio.Queue(maxsize=400)
    #     self.audio_out_queue = asyncio.Queue(maxsize=500)

    #     self.current_tasks = []
    #     self.bot_speaking = False
    #     self.history = []
    #     self.lock = asyncio.Lock()
    #     self.is_running = False
    #     self._chunk_count = 0

    #     # ✅ CONTROL FLAGS
    #     self.tts_started = False
    #     self.tts_semaphore = asyncio.Semaphore(1)

    #     self._playing_audio = False
    #     self._tts_start_time = 0
    #     self._vad_barge_in_count = 0

    # async def start(self):
    #     async with self.lock:
    #         if self.is_running:
    #             return self
    #         self.is_running = True

    #     logger.info("🚀 Realtime Engine (V16 STABLE) | Starting")

    #     try:
    #         await asyncio.wait_for(self.stt.connect(), timeout=10.0)
    #         logger.info("✅ STT Connected")
    #     except Exception as e:
    #         logger.error(f"❌ STT Connection Failed: {e}")
    #         self.is_running = False
    #         return self

    #     asyncio.create_task(self.pre_warm())
    #     self.listen_task = asyncio.create_task(self.listen_loop())
    #     return self

    # async def pre_warm(self):
    #     try:
    #         async for _ in run_agent_stream("hi", []): break
    #         async for _ in self.tts.send_text("hello"): 
    #             if chunk:
    #                 break
    #         logger.info("🔥 Pre-warmed")
    #     except:
    #         pass

    # async def listen_loop(self):
    #     partial_text = ""
    #     llm_started = False

    #     try:
    #         while self.is_running:
    #             chunk = await self.input_queue.get()
    #             if chunk is None:
    #                 break

    #             sample_rate, data = chunk

    #             self._chunk_count += 1
    #             if self._chunk_count % 100 == 0:
    #                 logger.info("🎙️ Audio flowing")

    #             # -------------------------
    #             # VAD + BARGE-IN
    #             # -------------------------
    #             pcm_16 = (data * 32767).astype(np.int16)
    #             frame_size = int(sample_rate * 0.02)

    #             if len(pcm_16) >= frame_size:
    #                 frame = pcm_16[-frame_size:].tobytes()

    #                 try:
    #                     is_speech = self.vad.is_speech(frame, sample_rate)
    #                 except:
    #                     is_speech = False

    #                 # ✅ GRACE PERIOD (ignore noise right after TTS starts)
    #                 now = asyncio.get_event_loop().time()
    #                 if now - self._tts_start_time < 0.6:
    #                     is_speech = False

    #                 if (
    #                     is_speech
    #                     and self.bot_speaking
    #                     and self.tts_started
    #                     and self._playing_audio
    #                 ):
    #                     self._vad_barge_in_count += 1

    #                     if self._vad_barge_in_count >= 25:
    #                         logger.info("⚡ BARGE-IN (Validated)")
    #                         await self.cancel_all()
    #                         self.bot_speaking = False
    #                         self._vad_barge_in_count = 0
    #                 else:
    #                     self._vad_barge_in_count = 0

    #             # -------------------------
    #             # ❗ BLOCK STT DURING TTS
    #             # -------------------------
    #             if self.bot_speaking:
    #                 continue

    #             # -------------------------
    #             # STT
    #             # -------------------------
    #             try:
    #                 stt_result = await asyncio.wait_for(
    #                     self.stt.send_audio(chunk),
    #                     timeout=0.4
    #                 )
    #             except asyncio.TimeoutError:
    #                 continue

    #             if not stt_result:
    #                 continue

    #             # -------------------------
    #             # EARLY TRIGGER
    #             # -------------------------
    #             if stt_result.get("partial"):
    #                 new_partial = stt_result["partial"]

    #                 if new_partial != partial_text:
    #                     partial_text = new_partial

    #                     words = partial_text.split()
    #                     has_pause = partial_text.endswith((".", "?", "!"))

    #                     if (len(words) >= 3 or has_pause) and not llm_started:
    #                         logger.info(f"⚡ TRIGGER: {partial_text}")

    #                         async with self.lock:
    #                             self.history.append([partial_text, "🤔 Thinking..."])
    #                             await self.push_chat_event()

    #                         task = asyncio.create_task(self.process_llm_tts(partial_text))
    #                         self.current_tasks.append(task)
    #                         task.add_done_callback(self._cleanup_task)

    #                         llm_started = True

    #             # -------------------------
    #             # FINAL
    #             # -------------------------
    #             if stt_result.get("final"):
    #                 final_text = stt_result.get("partial", partial_text)

    #                 if not any(t for t in self.current_tasks):
    #                     async with self.lock:
    #                         self.history.append([final_text, "🤔 Thinking..."])
    #                         await self.push_chat_event()

    #                     task = asyncio.create_task(self.process_llm_tts(final_text))
    #                     self.current_tasks.append(task)
    #                     task.add_done_callback(self._cleanup_task)

    #                 partial_text = ""
    #                 llm_started = False

    #     except Exception as e:
    #         logger.error(f"❌ listen_loop error: {e}")
    #     finally:
    #         logger.info("🛑 listen_loop stopped")

    # # -------------------------
    # # LLM + TTS
    # # -------------------------



    # async def process_llm_tts(self, text):
    #     logger.info("🏈 Pipeline Start")

    #     try:
    #         self.bot_speaking = True
    #         self.tts_started = False
    #         self._tts_start_time = asyncio.get_event_loop().time()

    #         full_response = ""

    #         # -------------------------
    #         # STREAM LLM → BUILD RESPONSE
    #         # -------------------------
    #         async for token in run_agent_stream(text, history=self.history[:-1]):
    #             full_response += token

    #         # -------------------------
    #         # CLEAN TEXT (CRITICAL)
    #         # -------------------------
    #         clean = clean_tts_text(full_response)

    #         if not clean or not any(c.isalnum() for c in clean):
    #             logger.warning(f"⚠️ Skipping TTS (invalid text): {clean}")
    #             return

    #         logger.info(f"🧠 FINAL LLM: {clean[:80]}")

    #         # -------------------------
    #         # UI UPDATE
    #         # -------------------------
    #         async with self.lock:
    #             if self.history and self.history[-1][1] == "🤔 Thinking...":
    #                 self.history[-1][1] = full_response
    #             await self.push_chat_event()

    #         # -------------------------
    #         # SINGLE TTS CALL
    #         # -------------------------
    #         slot = asyncio.Queue(maxsize=50)

    #         task = asyncio.create_task(self._tts_to_slot(clean, slot))
    #         self.current_tasks.append(task)
    #         task.add_done_callback(self._cleanup_task)

    #         # -------------------------
    #         # STREAM AUDIO OUT
    #         # -------------------------
    #         while True:
    #             item = await slot.get()
    #             if item is None:
    #                 break
    #             await self.safe_put(item)

    #     except Exception as e:
    #         logger.error(f"❌ process_llm_tts error: {e}")

    #     finally:
    #         self.bot_speaking = False
    #         self.tts_started = False
    #         self._playing_audio = False



    # # async def _tts_to_slot(self, text, slot):
    # #     t0 = asyncio.get_event_loop().time()
    # #     first_chunk = True
    # #     chunk_count = 0

    # #     try:
    # #         async with self.tts_semaphore:

    # #             gen = self.tts.send_text(text)

    # #             while True:
    # #                 try:
    # #                     chunk = await asyncio.wait_for(gen.__anext__(), timeout=5)
    # #                 except StopAsyncIteration:
    # #                     break
    # #                 except asyncio.TimeoutError:
    # #                     logger.warning(f"⏱️ TTS timeout for: '{text[:30]}'")
    # #                     break

    # #                 if not self.is_running:
    # #                     return

    # #                 if not chunk:
    # #                     continue

    # #                 if first_chunk:
    # #                     latency = (asyncio.get_event_loop().time() - t0) * 1000
    # #                     logger.info(f"⏱️ TTS First Chunk: {latency:.0f}ms | '{text[:20]}...'")

    # #                     self.tts_started = True
    # #                     self._playing_audio = True

    # #                     if len(chunk) > 44:
    # #                         chunk = chunk[44:]

    # #                     first_chunk = False

    # #                 try:
    # #                     audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0
    # #                 except:
    # #                     continue

    # #                 frame_size = 3200
    # #                 for i in range(0, len(audio), frame_size):
    # #                     frame = audio[i:i+frame_size]

    # #                     try:
    # #                         slot.put_nowait((16000, frame))
    # #                     except asyncio.QueueFull:
    # #                         pass

    # #                     chunk_count += 1

    # #         if chunk_count > 0:
    # #             logger.info(f"🔊 TTS Done | {chunk_count} frames")
    # #         else:
    # #             logger.warning(f"⚠️ TTS ZERO chunks | '{text[:40]}'")

    # #     except asyncio.CancelledError:
    # #         logger.info("🚫 TTS task cancelled")

    # #     finally:
    # #         try:
    # #             await slot.put(None)
    # #         except:
    # #             pass
    
    # # async def _tts_to_slot(self, text, slot):
    # #     t0 = asyncio.get_event_loop().time()

    # #     try:
    # #         async with self.tts_semaphore:

    # #             chunk = await asyncio.wait_for(
    # #                 self.tts.send_text(text),
    # #                 timeout=5
    # #             )

    # #             if not chunk:
    # #                 logger.warning(f"⚠️ TTS returned empty: '{text[:40]}'")
    # #                 return

    # #             latency = (asyncio.get_event_loop().time() - t0) * 1000
    # #             logger.info(f"⏱️ TTS First Chunk: {latency:.0f}ms | '{text[:20]}...'")

    # #             self.tts_started = True
    # #             self._playing_audio = True

    # #             # strip WAV header
    # #             if len(chunk) > 44:
    # #                 chunk = chunk[44:]

    # #             audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0

    # #             # ✅ stream into frames (IMPORTANT)
    # #             frame_size = 3200
    # #             for i in range(0, len(audio), frame_size):
    # #                 frame = audio[i:i+frame_size]
    # #                 await slot.put((16000, frame))

    # #             logger.info(f"🔊 TTS Done | frames={len(audio)//3200}")

    # #     except asyncio.TimeoutError:
    # #         logger.warning(f"⏱️ TTS timeout for: '{text[:30]}'")

    # #     except asyncio.CancelledError:
    # #         logger.info("🚫 TTS task cancelled")

    # #     except Exception as e:
    # #         logger.error(f"❌ TTS Slot Error: {e}")

    # #     finally:
    # #         self._playing_audio = False
    # #         try:
    # #             await slot.put(None)
    # #         except:
    # #             pass
    # #current version 20 march 11:37 am
    # async def _tts_to_slot(self, text, slot):
    #     t0 = asyncio.get_event_loop().time()
    #     first_chunk = True
    #     chunk_count = 0

    #     try:
    #         async with self.tts_semaphore:

    #             # ✅ CORRECT: treat as async generator
    #             async for chunk in self.tts.send_text(text):

    #                 if not self.is_running:
    #                     return

    #                 if not chunk:
    #                     continue

    #                 # -------------------------
    #                 # FIRST CHUNK LATENCY
    #                 # -------------------------
    #                 if first_chunk:
    #                     latency = (asyncio.get_event_loop().time() - t0) * 1000
    #                     logger.info(
    #                         f"⏱️ TTS First Chunk: {latency:.0f}ms | '{text[:30]}'"
    #                     )

    #                     self.tts_started = True
    #                     self._playing_audio = True

    #                     first_chunk = False

    #                 # -------------------------
    #                 # SAFE DECODE
    #                 # -------------------------
    #                 try:
    #                     audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0
    #                 except Exception as e:
    #                     logger.warning(f"⚠️ Audio decode failed: {e}")
    #                     continue

    #                 if audio.size == 0:
    #                     continue

    #                 # -------------------------
    #                 # FRAME STREAMING (IMPORTANT)
    #                 # -------------------------
    #                 frame_size = 2000  # ~200ms
    #                 for i in range(0, len(audio), frame_size):
    #                     frame = audio[i:i + frame_size]
                        

    #                     await slot.put((16000, frame))
    #                     # try:
    #                     #     slot.put_nowait((16000, frame))
    #                     # except asyncio.QueueFull:
    #                     #     # drop oldest (low-latency strategy)
    #                     #     try:
    #                     #         _ = slot.get_nowait()
    #                     #     except:
    #                     #         pass
    #                     #     try:
    #                     #         slot.put_nowait((16000, frame))
    #                     #     except:
    #                     #         pass

    #                     chunk_count += 1
                    
    #                 if chunk_count == 0:
    #                         logger.warning(f"🔁 Retrying TTS: '{text[:30]}'")

    #                         async for chunk in self.tts.send_text(text):
    #                             if chunk:
    #                                 audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32767.0
    #                                 await slot.put((16000, audio))
    #                                 chunk_count += 1


    #         # -------------------------
    #         # DEBUG VISIBILITY
    #         # -------------------------
    #         if chunk_count > 0:
    #             logger.info(f"🔊 TTS Done | frames={chunk_count}")
    #         else:
    #             logger.warning(f"⚠️ TTS ZERO chunks | '{text[:40]}'")

    #     except asyncio.CancelledError:
    #         logger.info("🚫 TTS task cancelled")

    #     except Exception as e:
    #         logger.error(f"❌ TTS Slot Error: {type(e).__name__}: {e}")

    #     finally:
    #         self._playing_audio = False
    #         try:
    #             await slot.put(None)
    #         except:
    #             pass

            
    # async def safe_put(self, item):
    #     try:
    #         self.audio_out_queue.put_nowait(item)
    #     except asyncio.QueueFull:
    #         logger.warning("⚠️ Dropping audio")

    # async def push_chat_event(self):
    #     await self.safe_put({
    #         "type": "chat",
    #         "history": self.history.copy()
    #     })

    # def _cleanup_task(self, task):
    #     if task in self.current_tasks:
    #         self.current_tasks.remove(task)

    # async def cancel_all(self):
    #     for t in self.current_tasks:
    #         t.cancel()
    #     self.current_tasks.clear()

    # async def close(self):
    #     async with self.lock:
    #         if not self.is_running:
    #             return
    #         self.is_running = False
    #     await self.stt.close()
    #     logger.info("🛑 Engine closed")

import asyncio
import re
import numpy as np
import webrtcvad
import base64
from app.core.logger import logger
from app.streaming.stt_ws import SarvamSTTWebSocket
from app.streaming.tts_ws import SarvamTTSWebSocket
from app.agent.orchestrator import run_agent_stream
from app.core.config import settings


def clean_tts_text(text: str, preserve_punctuation: bool = False) -> str:
    """
    Minimal Markdown stripper for bulbul:v3.
    
    bulbul:v3 has preprocessing ALWAYS ON — it natively handles:
      numbers, dates, currencies (₹, $), abbreviations, percentages.
    We must NOT over-clean or we will conflict with the model's own logic.
    Our ONLY job: remove Markdown formatting the model can't interpret.
    """
    # Strip bold/italic markers but keep the words inside
    text = text.replace("**", "").replace("__", "").replace("*", "")
    
    # Strip heading markers (## Heading -> Heading)
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    
    # Strip inline code backticks
    text = re.sub(r"`+", "", text)
    
    # Strip leading bullet/dash markers (- item or * item at line start)
    text = re.sub(r"^[-*]\s+", "", text, flags=re.MULTILINE)
    
    # --- VOICE-SPECIFIC PUNCTUATION HANDLING (V18.2) ---
    
    # 2. Comma Spacing (Ensure a micro-pause after literal commas, but NOT in numbers)
    text = re.sub(r",([^\s\d])", r", \1", text)

    # 3. Slash Handling for normal text (e.g. 'Credit/Debit' -> 'Credit or Debit')
    # Use a specific regex that only targets slashes between words (no URLs)
    text = re.sub(r"\b(\w+)/(\w+)\b", r"\1 or \2", text)

    # 4. Phonetic Normalization for Banking Terms (Vocal Excellence 2.0)
    text = re.sub(r"\bATM\b", "A T M", text, flags=re.IGNORECASE)
    text = re.sub(r"\bEMI\b", "E M I", text, flags=re.IGNORECASE)
    text = re.sub(r"\bFD\b", "Fixed Deposit", text, flags=re.IGNORECASE)
    text = re.sub(r"\bKYC\b", "K Y C", text, flags=re.IGNORECASE)
    text = re.sub(r"\bRD\b", "Recurring Deposit", text, flags=re.IGNORECASE)
    text = re.sub(r"₹", " rupees ", text)
    text = re.sub(r"\bRs\b", " rupees ", text, flags=re.IGNORECASE)

    if not preserve_punctuation:
        text = re.sub(r"^[\s.,!?;:]+", "", text)
    
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"([a-zA-Z])\1{2,}", r"\1", text)
    
    return text


def _split_after_n_words(text: str, word_limit: int) -> tuple[str, str]:
    words = text.split()
    if len(words) <= word_limit:
        return text.strip(), ""

    segment_words = words[:word_limit]
    remainder_words = words[word_limit:]
    return " ".join(segment_words).strip(), " ".join(remainder_words).strip()


def extract_tts_segment(buffer: str) -> tuple[str, str]:
    """
    Flush shorter, speech-friendly segments for lower TTS first-byte latency.
    Prefer punctuation after 5-8 words, otherwise force a split around 12 words.
    """
    normalized = re.sub(r"\s+", " ", buffer).strip()
    if not normalized:
        return "", ""

    words = normalized.split()
    word_count = len(words)

    sentence_match = re.search(r"^(.+?[.!?])(?:\s|$)", normalized)
    if sentence_match and word_count >= 5:
        segment = sentence_match.group(1).strip()
        remainder = normalized[sentence_match.end():].strip()
        return segment, remainder

    clause_match = re.search(r"^(.+?[,;:])(?:\s|$)", normalized)
    if clause_match and word_count >= 8:
        segment = clause_match.group(1).strip()
        remainder = normalized[clause_match.end():].strip()
        return segment, remainder

    if word_count >= 12:
        return _split_after_n_words(normalized, 12)

    return "", normalized


class RealtimeEngine:
    def __init__(self):
        self.stt = SarvamSTTWebSocket()
        self.tts = SarvamTTSWebSocket()
        self.vad = webrtcvad.Vad(3) # Most aggressive (Level 3) for noise suppression

        self.input_queue = asyncio.Queue(maxsize=400)
        
        # INCREASED QUEUE SIZE + BACKPRESSURE SUPPORT
        self.audio_out_queue = asyncio.Queue(maxsize=1000)

        self.current_tasks = []
        self.bot_speaking = False
        self.history = []
        self.lock = asyncio.Lock()
        self.is_running = False

        self.tts_started = False
        self.tts_semaphore = asyncio.Semaphore(1)
        self.active_thinking_task = None
        self.current_bot_text = ""

        self._playing_audio = False
        self._tts_start_time = 0
        self._vad_barge_in_count = 0

        # 🔥 PERSISTENCE & LATENCY (V18.6)
        self.master_tts_queue = asyncio.Queue()
        self._processed_intent = False
        self.current_tts_lang = "en-IN"
        self._last_bot_speak_time = 0 # For echo suppression
        self.current_utterance_id = 0
        self._turn_open = False
        self._final_dispatched = False
        self._tts_segment_counter = 0
        self._segment_playback_events = {}

        # --- AUDIO CACHE (Sub-50ms static playback) ---
        self.audio_cache = {}
        self._load_audio_cache()

    def _load_audio_cache(self):
        """Loads pre-synthesized audio chunks from static directory."""
        import os
        cache_dir = "app/static/audio"
        if not os.path.exists(cache_dir):
            return
        
        for f in os.listdir(cache_dir):
            if f.endswith(".raw"):
                name = f.replace(".raw", "")
                path = os.path.join(cache_dir, f)
                try:
                    with open(path, "rb") as audio_file:
                        self.audio_cache[name] = audio_file.read()
                    logger.info(f"💾 Cached Audio Loaded: {name} ({len(self.audio_cache[name])} bytes)")
                except Exception as e:
                    logger.error(f"⚠️ Failed to load audio cache {f}: {e}")

    def _new_segment(self, label: str, *, text: str | None = None, cache_key: str | None = None):
        self._tts_segment_counter += 1
        segment_id = self._tts_segment_counter
        event = asyncio.Event()
        self._segment_playback_events[segment_id] = event
        item = {
            "type": "tts_segment",
            "segment_id": segment_id,
            "label": label,
        }
        if text is not None:
            item["text"] = text
        if cache_key is not None:
            item["cache_key"] = cache_key
        return item, segment_id, event

    async def mark_segment_played(self, segment_id: int, label: str | None = None):
        event = self._segment_playback_events.pop(segment_id, None)
        if event:
            logger.info(f"TTS Segment Playback Complete | id={segment_id} | label={label}")
            event.set()

    async def _wait_for_segment_playback(self, segment_id: int, timeout: float = 5.0):
        event = self._segment_playback_events.get(segment_id)
        if not event:
            return
        try:
            await asyncio.wait_for(event.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"TTS Segment Playback Wait Timed Out | id={segment_id}")
            self._segment_playback_events.pop(segment_id, None)

    async def start(self):
        async with self.lock:
            if self.is_running:
                return self
            self.is_running = True

        logger.info("🚀 Realtime Engine FINAL | Starting")

        await self.stt.connect()

        asyncio.create_task(self.pre_warm())
        asyncio.create_task(self.listen_loop())
        # 🔥 Start the permanent TTS session
        asyncio.create_task(self._tts_manager_loop())
        return self

    async def pre_warm(self):
        try:
            async for _ in run_agent_stream("hi", []):
                break

            async for chunk in self.tts.send_text("hello"):
                if chunk:
                    break

            logger.info("🔥 Pre-warmed")
        except:
            pass

    async def listen_loop(self):
        partial_text = ""

        while self.is_running:
            chunk = await self.input_queue.get()
            if chunk is None:
                break

            sample_rate, data = chunk

            pcm_16 = (data * 32767).astype(np.int16)
            frame_size = int(sample_rate * 0.02)
            # logger.info(f"🎧 TTS sample rate: {sample_rate}")

            if len(pcm_16) >= frame_size:
                frame = pcm_16[-frame_size:].tobytes()

                try:
                    is_speech = self.vad.is_speech(frame, sample_rate) # (VAD 2.0) Raised from 5 to 8 (160ms) for 100% kiosk noise immunity
                except:
                    is_speech = False

                now = asyncio.get_event_loop().time()
                # VAD 2.0: Suppress barge-in only for the first 1.2s to avoid echo, then be ultra-sensitive
                if now - self._tts_start_time < 1.2:
                    is_speech = False

                if (
                    is_speech
                    and self.bot_speaking
                    and self.tts_started
                    and self._playing_audio
                ):
                    self._vad_barge_in_count += 1

                    # (VAD 2.0) Adjusted from 5 to 8 (160ms) to ensure it's human speech, not just noise floor spike
                    if self._vad_barge_in_count >= 8:
                        logger.info("⚡ VAD BARGE-IN TRIGGERED (Ultra-Robust)")
                        await self.cancel_all("VAD")
                        self.bot_speaking = False
                        self._vad_barge_in_count = 0
                else:
                    self._vad_barge_in_count = 0

            # ALWAYS send audio to STT to maintain server context and allow barge-in
            try:
                stt_result = await asyncio.wait_for(
                    self.stt.send_audio(chunk), timeout=0.4
                )
            except asyncio.TimeoutError:
                stt_result = None

            if not stt_result:
                continue

            # -------------------------
            # PROCESS STT RESULTS
            # -------------------------
            if stt_result.get("speech_started"):
                self.current_utterance_id += 1
                self._turn_open = True
                self._final_dispatched = False
                partial_text = ""

            if stt_result.get("partial"):
                new_partial = stt_result["partial"]
                if new_partial != partial_text:
                    if not self._turn_open:
                        self.current_utterance_id += 1
                        self._turn_open = True
                        self._final_dispatched = False
                    partial_text = new_partial
                    now = asyncio.get_event_loop().time()

                    # 🚫 ECHO SUPPRESSION (Isolation Window)
                    # Ignore STT if it happened within 600ms of bot starting to speak.
                    if (now - self._last_bot_speak_time < 0.6):
                        continue

                    # BARGE-IN TRIGGER (STT): 3 words minimum for interruption
                    if self.bot_speaking and self.tts_started and len(partial_text.split()) >= 3:
                        logger.info(f"⚡ STT PARTIAL BARGE-IN: {partial_text}")
                        await self.cancel_all("STT-Partial")
                        self.bot_speaking = False

                    # AGGRESSIVE TRIGGER: 2 words to start thinking (Vapi style)
                    if False:
                        llm_started = True
                        await self.cancel_all("Partial-Trigger")
                        self._processed_intent = False
                        
                        async with self.lock:
                            self.history.append([partial_text, "🤔 Thinking..."])
                            await self.push_chat_event()

                        task = asyncio.create_task(
                            self.process_llm_tts(partial_text, self.current_utterance_id)
                        )
                        self.current_tasks.append(task)
                        task.add_done_callback(self._cleanup_task)

            final_text = stt_result.get("partial", partial_text)
            if stt_result.get("final") or stt_result.get("speech_ended"):
                # BARGE-IN TRIGGER (Final sentence)
                # VAD 2.0: Reduced final grace period to 1.2s
                now = asyncio.get_event_loop().time()
                if self.bot_speaking and final_text and (now - self._tts_start_time > 1.2):
                    logger.info(f"⚡ STT FINAL BARGE-IN: {final_text}")
                    await self.cancel_all("STT-Final")
                    self.bot_speaking = False

                # If no partial was triggered yet (short sentence)
                if final_text and not self._final_dispatched:
                    if not self._turn_open:
                        self.current_utterance_id += 1
                        self._turn_open = True
                    self._final_dispatched = True
                    # 🔄 NEW: Ensure clean slate for final sentence
                    await self.cancel_all("New-Turn-Final")
                    self._processed_intent = False
                    
                    async with self.lock:
                        self.history.append([final_text, "🤔 Thinking..."])
                        await self.push_chat_event()

                    task = asyncio.create_task(
                        self.process_llm_tts(final_text, self.current_utterance_id)
                    )
                    self.current_tasks.append(task)
                    task.add_done_callback(self._cleanup_task)

                if stt_result.get("speech_ended"):
                    partial_text = ""
                    self._turn_open = False

    async def _tts_manager_loop(self):
        """
        🚀 PERSISTENT TTS MANAGER (V18.5)
        Maintains a SINGLE WebSocket session for the entire session.
        Listens to master_tts_queue for sentences.
        """
        from sarvamai.types import AudioOutput, EventResponse
        import traceback
        
        # Initial defaults
        model = getattr(settings, "SARVAM_TTS_MODEL", "bulbul:v3")
        TTS_SAMPLE_RATE = 24000

        while self.is_running:
            try:
                async with self.tts.session(model=model, send_completion_event=True) as ws:
                    logger.info("🔗 TTS Persistent WebSocket Open")
                    
                    await ws.configure(
                        target_language_code=self.current_tts_lang,
                        speaker="ritu",
                        pace=1.0,
                        output_audio_codec="wav",
                        speech_sample_rate=TTS_SAMPLE_RATE
                    )

                    while self.is_running:
                        item = await self.master_tts_queue.get()
                        if item is None:
                            break
                        
                        # 🎯 V18.7: Handle Cached Audio (Sub-50ms)
                        if isinstance(item, dict) and item.get("type") == "tts_segment" and "cache_key" in item:
                            key = item["cache_key"]
                            segment_id = item["segment_id"]
                            label = item.get("label", key)
                            logger.info(f"TTS Segment Queued | id={segment_id} | label={label}")
                            audio_chunk = self.audio_cache.get(key)
                            if audio_chunk:
                                logger.info(f"🚀 PLAYING CACHED AUDIO: {key}")
                                # Mark as speaking for barge-in detection
                                now = asyncio.get_event_loop().time()
                                self._tts_start_time = now
                                self._last_bot_speak_time = now
                                self.tts_started = True; self._playing_audio = True
                                logger.info(f"TTS Segment First Audio | id={segment_id} | label={label} | cached=true")
                                await self.safe_put((TTS_SAMPLE_RATE, audio_chunk))
                                logger.info(f"TTS Segment Final Audio | id={segment_id} | label={label} | cached=true")
                                await self.safe_put({
                                    "type": "segment_end",
                                    "segment_id": segment_id,
                                    "label": label,
                                })
                            continue
                        
                        # Handle language change signal
                        if isinstance(item, dict) and "lang" in item:
                            new_lang = item["lang"]
                            if new_lang != self.current_tts_lang:
                                logger.info(f"🔄 Reconfiguring TTS Language: {new_lang}")
                                await ws.configure(target_language_code=new_lang, speaker="ritu")
                                self.current_tts_lang = new_lang
                            continue

                        # Execute TTS for the segment
                        if isinstance(item, dict) and item.get("type") == "tts_segment":
                            text = item.get("text", "")
                            segment_id = item["segment_id"]
                            label = item.get("label", f"segment-{segment_id}")
                        else:
                            text = item
                            segment_id = None
                            label = "legacy"
                        logger.info(f"🎙️ TTS Request | Segment: {text[:60]}...")
                        logger.info(f"TTS Segment Queued | id={segment_id} | label={label} | text={text[:60]}...")
                        self.tts_started = False
                        
                        await ws.convert(text)
                        if hasattr(ws, "flush"): await ws.flush()

                        t0 = asyncio.get_event_loop().time()
                        leftover = b""
                        segment_voiced = False
                        first_audio_logged = False
                        
                        async for message in ws:
                            is_audio = isinstance(message, AudioOutput) or (hasattr(message, "data") and hasattr(message.data, "audio"))
                            is_event = isinstance(message, EventResponse) or (hasattr(message, "data") and hasattr(message.data, "event_type"))

                            if is_audio:
                                raw_chunk = base64.b64decode(message.data.audio)
                                if raw_chunk.startswith(b'RIFF') and len(raw_chunk) > 44:
                                    raw_chunk = raw_chunk[44:]
                                
                                chunk = leftover + raw_chunk
                                if len(chunk) % 2 != 0:
                                    leftover = chunk[-1:]; chunk = chunk[:-1]
                                else: leftover = b""

                                if chunk:
                                    if not segment_voiced:
                                        now = asyncio.get_event_loop().time()
                                        self._tts_start_time = now
                                        self._last_bot_speak_time = now # 🎯 Update for echo suppression
                                        self.tts_started = True; self._playing_audio = True
                                        segment_voiced = True
                                    
                                    if segment_voiced and not first_audio_logged:
                                        logger.info(
                                            f"TTS Segment First Audio | id={segment_id} | label={label} | latency_ms={(asyncio.get_event_loop().time() - t0) * 1000:.0f}"
                                        )
                                        first_audio_logged = True
                                    await self.safe_put((TTS_SAMPLE_RATE, chunk))

                            elif is_event and message.data.event_type == "final":
                                latency = (asyncio.get_event_loop().time() - t0) * 1000
                                logger.info(f"✅ TTS Segment Done | Latency: {latency:.0f}ms")
                                logger.info(f"TTS Segment Final Audio | id={segment_id} | label={label} | latency_ms={latency:.0f}")
                                if segment_id is not None:
                                    await self.safe_put({
                                        "type": "segment_end",
                                        "segment_id": segment_id,
                                        "label": label,
                                    })
                                break

            except Exception as e:
                logger.error(f"⚠️ TTS Manager Error: {type(e).__name__}: {e}. Reconnecting...")
                await asyncio.sleep(2)

    async def process_llm_tts(self, text: str, utterance_id: int):
        """
        AI Pipeline optimized for Persistent TTS and Deduplicated Routing.
        """
        if not text:
            return
        if utterance_id != self.current_utterance_id:
            logger.info(f"Skipping stale utterance {utterance_id}")
            return
        
        # 🟢 1. ROUTER DEDUPLICATION
        from app.agent.orchestrator import get_fast_speculative_intent
        if not self._processed_intent:
            intent = get_fast_speculative_intent(text)
            if intent:
                logger.info(f"⚡ Rule-based Router Match: {intent}")
                self._processed_intent = True

        # Detect Language
        query_lang = "en-IN"
        if any("\u0900" <= c <= "\u097f" for c in text): query_lang = "hi-IN"
        
        # Update TTS Manager language
        await self.master_tts_queue.put({"lang": query_lang})

        self.active_thinking_task = asyncio.current_task()
        
        try:
            self.bot_speaking = True
            token_count = 0; segment_count = 0
            full_response = ""; tts_buffer = ""
            last_spoken_segment_id = None

            async for chunk in run_agent_stream(text, self.history[:-1]):
                # -------------------------
                # SPECULATIVE FILLER (V15.0)
                # -------------------------
                if isinstance(chunk, dict):
                    if chunk.get("type") == "intent":
                        filler = chunk.get("filler")
                        if filler:
                            if query_lang == "hi-IN" and "moment" in filler:
                                filler = "एक क्षण रुकें, मैं जानकारी निकाल रहा हूँ।"
                            
                            # 🎯 LATENCY FIX: Check Audio Cache for fillers
                            cache_map = {
                                "One moment": "fetching_data",
                                "एक क्षण": "fetching_data_hi" # Example
                            }
                            found_cache = False
                            for key, cache_name in cache_map.items():
                                if key in filler and cache_name in self.audio_cache:
                                    logger.info(f"⚡ CACHE HIT (Speculative): {cache_name}")
                                    filler_item, _, _ = self._new_segment(
                                        cache_name,
                                        cache_key=cache_name,
                                    )
                                    await self.master_tts_queue.put(filler_item)
                                    found_cache = True
                                    break
                            
                            if not found_cache:
                                logger.info(f"📤 Speculative Filler ({query_lang}): {filler}")
                                filler_item, _, _ = self._new_segment(
                                    "speculative-filler",
                                    text=filler,
                                )
                                await self.master_tts_queue.put(filler_item)
                    continue

                token = chunk
                full_response += token
                tts_buffer += token
                token_count += 1

                if utterance_id != self.current_utterance_id:
                    logger.info(f"Stopping stale utterance stream {utterance_id}")
                    return

                while True:
                    sentence, remainder = extract_tts_segment(tts_buffer)
                    if not sentence:
                        break

                    tts_buffer = remainder
                    clean_segment = clean_tts_text(sentence, preserve_punctuation=True)
                    if clean_segment.strip():
                        segment_count += 1
                        logger.info(f"📤 TTS Segment [{segment_count}]: {clean_segment[:70]}...")
                        segment_item, last_spoken_segment_id, _ = self._new_segment(
                            f"response-{segment_count}",
                            text=clean_segment,
                        )
                        await self.master_tts_queue.put(segment_item)

            # Final Flush
            if tts_buffer.strip():
                clean_segment = clean_tts_text(tts_buffer, preserve_punctuation=True)
                if clean_segment.strip():
                    segment_count += 1
                    segment_item, last_spoken_segment_id, _ = self._new_segment(
                        f"response-{segment_count}",
                        text=clean_segment,
                    )
                    await self.master_tts_queue.put(segment_item)

            logger.info(f"✅ LLM Done | Tokens: {token_count} | Segments: {segment_count}")

            # 🎯 V18.7: Add closing phrases from cache for 0-latency end of turn (Drive-Thru style)
            if last_spoken_segment_id is not None:
                await self._wait_for_segment_playback(last_spoken_segment_id)

            if segment_count > 0:
                disclaimer_item, _, _ = self._new_segment(
                    "security-disclaimer",
                    cache_key="security_disclaimer",
                )
                anything_else_item, _, _ = self._new_segment(
                    "anything-else",
                    cache_key="anything_else",
                )
                await self.master_tts_queue.put(disclaimer_item)
                await self.master_tts_queue.put(anything_else_item)

            async with self.lock:
                if self.history and self.history[-1][1] == "🤔 Thinking...":
                    self.history[-1][1] = full_response
                await self.push_chat_event()

        finally:
            self.bot_speaking = False
            self.tts_started = False
            self._playing_audio = False

    async def safe_put(self, item):
        """
        Put items into the outbound queue with backpressure support.
        🔥 CRITICAL: We now AWAIT the put. This provides the necessary
        backpressure to stop the TTS session worker if the audio bridge is full.
        """
        try:
            await self.audio_out_queue.put(item)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"⚠️ Error putting to audio_out_queue: {e}")

    async def push_chat_event(self):
        await self.safe_put({
            "type": "chat",
            "history": self.history.copy()
        })

    def _cleanup_task(self, task):
        if task in self.current_tasks:
            self.current_tasks.remove(task)

    async def cancel_all(self, reason="Unknown"):
        logger.info(f"🛑 CANCELLING ALL TASKS | Reason: {reason}")
        
        # 1. STOP BOT SPEECH IMMEDIATELY (VAD 2.0 Cleanup)
        # Prevents bot from "trailing off" for 2-3 seconds after being interrupted
        if hasattr(self, "audio_track") and self.audio_track:
            self.audio_track.stop()

        # 2. Cancel all background LLM/TTS tasks
        for t in self.current_tasks:
            t.cancel()
        self.current_tasks.clear()

        # 3. DRAIN THE AUDIO OUT QUEUE
        # This prevents old audio frames from playing when a new turn starts
        while not self.audio_out_queue.empty():
            try:
                self.audio_out_queue.get_nowait()
            except:
                break
        
        # 4. Reset state flags
        self.current_bot_text = "" # Clear partially generated text
        self._playing_audio = False
        self.bot_speaking = False
        self.tts_started = False
        for event in self._segment_playback_events.values():
            event.set()
        self._segment_playback_events.clear()
        
        # SEND STOP SIGNAL TO WEBRTC BRIDGE
        # This clears the BotAudioTrack's internal 1.5s buffer
        await self.safe_put({"type": "stop"})

    async def close(self):
        self.is_running = False
        try:
            self.master_tts_queue.put_nowait(None)
        except asyncio.QueueFull:
            pass
        await self.stt.close()
        logger.info("🛑 Engine closed")
