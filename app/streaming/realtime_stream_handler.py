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


def clean_tts_text(text: str) -> str:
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
    
    # --- VOICE-SPECIFIC PUNCTUATION HANDLING (V18.1) ---
    
    # 1. URL Expansion for Speech (e.g. 'domain.com/path' -> 'domain dot com slash path')
    # This ensures the TTS reads the link naturally without rushing or skipping.
    def url_to_speech(match):
        u = match.group(0)
        # Remove protocol for cleaner speech
        u = re.sub(r"https?:\/\/(www\.)?", "", u)
        u = u.replace(".", " dot ").replace("/", " slash ")
        return u
    
    url_pattern = r"https?:\/\/[^\s]+"
    text = re.sub(url_pattern, url_to_speech, text)

    # 2. Comma Spacing (Ensure a micro-pause after every comma)
    text = re.sub(r",([^\s])", r", \1", text)

    # 3. Slash Handling for normal text (e.g. 'Credit/Debit' -> 'Credit or Debit')
    # If a slash is between words and not a URL, add spaces or replace with 'and'
    text = re.sub(r"(\w)/(\w)", r"\1 or \2", text)

    # 4. Phonetic Normalization for Banking Terms (Vocal Excellence 2.0)
    # We space out abbreviations so the TTS speaks them as letters (A-T-M) 
    # and expand symbols for clarity.
    text = re.sub(r"\bATM\b", "A T M", text, flags=re.IGNORECASE)
    text = re.sub(r"\bEMI\b", "E M I", text, flags=re.IGNORECASE)
    text = re.sub(r"\bFD\b", "Fixed Deposit", text, flags=re.IGNORECASE)
    text = re.sub(r"\bKYC\b", "K Y C", text, flags=re.IGNORECASE)
    text = re.sub(r"\bRD\b", "Recurring Deposit", text, flags=re.IGNORECASE)
    text = re.sub(r"₹", " rupees ", text)
    text = re.sub(r"\bRs\b", " rupees ", text, flags=re.IGNORECASE)

    # Strip leading punctuation/spaces that could cause TTS mis-cues
    text = re.sub(r"^[\s.,!?;:]+", "", text)
    
    # Collapse multiple spaces and newlines
    text = re.sub(r"\s+", " ", text).strip()
    
    # FIX duplicate chars (hallucinations like 'generaal')
    text = re.sub(r"(.)\1{2,}", r"\1", text)
    
    return text


class RealtimeEngine:
    def __init__(self):
        self.stt = SarvamSTTWebSocket()
        self.tts = SarvamTTSWebSocket()
        self.vad = webrtcvad.Vad(3) # Most aggressive (Level 3) for noise suppression

        self.input_queue = asyncio.Queue(maxsize=400)
        self.audio_out_queue = asyncio.Queue(maxsize=500)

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

    async def start(self):
        async with self.lock:
            if self.is_running:
                return self
            self.is_running = True

        logger.info("🚀 Realtime Engine FINAL | Starting")

        await self.stt.connect()

        asyncio.create_task(self.pre_warm())
        asyncio.create_task(self.listen_loop())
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
        llm_started = False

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
                    is_speech = self.vad.is_speech(frame, sample_rate)
                except:
                    is_speech = False

                now = asyncio.get_event_loop().time()
                # VAD 2.0: Suppress barge-in only for the first 0.8s to avoid echo, then be ultra-sensitive
                if now - self._tts_start_time < 0.8:
                    is_speech = False

                if (
                    is_speech
                    and self.bot_speaking
                    and self.tts_started
                    and self._playing_audio
                ):
                    self._vad_barge_in_count += 1

                    # Reduced from 10 to 3 for snap-interruptions (60ms)
                    if self._vad_barge_in_count >= 3:
                        logger.info("⚡ VAD BARGE-IN TRIGGERED (VAD 2.0)")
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
            if stt_result.get("partial"):
                new_partial = stt_result["partial"]
                if new_partial != partial_text:
                    partial_text = new_partial

                    # BARGE-IN TRIGGER (STT): If user has spoken 2+ words, stop bot
                    # VAD 2.0: Reduced grace period to 0.8s and word count to 2
                    now = asyncio.get_event_loop().time()
                    if self.bot_speaking and self.tts_started and len(partial_text.split()) >= 2 and (now - self._tts_start_time > 0.8):
                        logger.info(f"⚡ STT PARTIAL BARGE-IN: {partial_text}")
                        await self.cancel_all("STT-Partial")
                        self.bot_speaking = False

                    if len(partial_text.split()) >= 3 and not llm_started:
                        llm_started = True
                        async with self.lock:
                            self.history.append([partial_text, "🤔 Thinking..."])
                            await self.push_chat_event()

                        task = asyncio.create_task(self.process_llm_tts(partial_text))
                        self.current_tasks.append(task)
                        task.add_done_callback(self._cleanup_task)

            final_text = stt_result.get("partial", partial_text)
            if stt_result.get("final") or stt_result.get("speech_ended"):
                # BARGE-IN TRIGGER (Final sentence)
                # VAD 2.0: Reduced final grace period to 1.0s
                now = asyncio.get_event_loop().time()
                if self.bot_speaking and final_text and (now - self._tts_start_time > 1.0):
                    logger.info(f"⚡ STT FINAL BARGE-IN: {final_text}")
                    await self.cancel_all("STT-Final")
                    self.bot_speaking = False

                # If no partial was triggered yet (short sentence)
                if final_text and not llm_started:
                    async with self.lock:
                        self.history.append([final_text, "🤔 Thinking..."])
                        await self.push_chat_event()

                    task = asyncio.create_task(self.process_llm_tts(final_text))
                    self.current_tasks.append(task)
                    task.add_done_callback(self._cleanup_task)

                partial_text = ""
                llm_started = False

    async def _tts_session_worker(self, sentence_queue):
        """Worker that manages a SINGLE persistent TTS session for the whole response."""
        from sarvamai.types import AudioOutput, EventResponse
        # Scoped imports to satisfy all environments
        import base64
        import numpy as np
        from app.core.config import settings

        target_language = getattr(settings, "TTS_LANGUAGE", "en-IN")
        model = getattr(settings, "SARVAM_TTS_MODEL", "bulbul:v3")
        
        TTS_SAMPLE_RATE = 24000  # Max supported rate for bulbul:v3 in streaming mode
        is_first_sentence = True  # Pre-roll only on first sentence to avoid first-word click

        import traceback
        try:
            # Connect to the session (Unified for Sarvam / XTTS)
            async with self.tts.session(
                model=model,
                send_completion_event=True,
            ) as ws:
                # Configure the session if needed (XTTS provides a mock-pass)
                await ws.configure(
                    target_language_code=target_language,
                    speaker="ritu", # ID for Sarvam, ignored/mapped by XTTS mock
                    pace=1.0, # V2.0: Reduced from 1.2 for human-level clarity
                    output_audio_codec="wav",
                    speech_sample_rate=TTS_SAMPLE_RATE,
                )
                logger.info(f"🎚️ TTS Configured | Provider: sarvam | Model: {model} | Rate: {TTS_SAMPLE_RATE}Hz")

                while True:
                    text = await sentence_queue.get()
                    if text is None: break

                    logger.info(f"🎙️ TTS Request | Segment: {text[:50]}...")
                    await ws.convert(text)
                    if hasattr(ws, "flush"):
                        await ws.flush()

                    t0 = asyncio.get_event_loop().time()
                    leftover = b""

                    # Micro pre-roll ONLY for first sentence (prevents first-word click)
                    # Subsequent sentences stream immediately to avoid inter-sentence silence gaps
                    if is_first_sentence:
                        pre_roll_buffer = b""
                        pre_roll_size = 2000  # ~40ms — just enough to prevent a click
                        pre_roll_done = False
                    else:
                        pre_roll_done = True  # Skip pre-roll for continuation sentences

                    try:
                        async for message in ws:
                            is_audio = isinstance(message, AudioOutput) or (hasattr(message, "data") and hasattr(message.data, "audio"))
                            is_event = isinstance(message, EventResponse) or (hasattr(message, "data") and hasattr(message.data, "event_type"))

                            if is_audio:
                                raw_chunk = base64.b64decode(message.data.audio)
                                chunk = leftover + raw_chunk

                                if len(chunk) % 2 != 0:
                                    leftover = chunk[-1:]
                                    chunk = chunk[:-1]
                                else:
                                    leftover = b""

                                if chunk.startswith(b'RIFF'):
                                    chunk = chunk[44:]
                                
                                if not chunk: 
                                    continue

                                if not pre_roll_done:
                                    pre_roll_buffer += chunk
                                    if len(pre_roll_buffer) >= pre_roll_size:
                                        await self.safe_put((TTS_SAMPLE_RATE, pre_roll_buffer))
                                        pre_roll_done = True
                                        self.tts_started = True
                                        self._tts_start_time = asyncio.get_event_loop().time()
                                    continue

                                await self.safe_put((TTS_SAMPLE_RATE, chunk))

                            elif is_event and message.data.event_type == "final":
                                latency = (asyncio.get_event_loop().time() - t0) * 1000
                                logger.info(f"✅ TTS Segment Done | Latency: {latency:.0f}ms")
                                break

                    except Exception as e:
                        logger.warning(f"⚠️ TTS Stream Interrupted: {e}")
                    finally:
                        # Ensure any partial audio is played
                        if not pre_roll_done and pre_roll_buffer:
                            await self.safe_put((TTS_SAMPLE_RATE, pre_roll_buffer))
                            pre_roll_done = True
                            self.tts_started = True
                            self._tts_start_time = asyncio.get_event_loop().time()
                        
                        is_first_sentence = False
        except Exception:
            logger.error(f"❌ TTS Worker Fatal Error:\n{traceback.format_exc()}")
        finally:
            self._playing_audio = False
            logger.info("🛑 TTS Session Worker Closed")

    async def process_llm_tts(self, text):
        # Cancel any previous active thinking task to prevent overlap
        if self.active_thinking_task and not self.active_thinking_task.done():
            self.active_thinking_task.cancel()
        
        self.active_thinking_task = asyncio.current_task()
        
        try:
            self.bot_speaking = True
            self.current_bot_text = ""
            self.tts_started = False
            self._tts_start_time = asyncio.get_event_loop().time()

            full_response = ""
            tts_buffer = ""
            token_count = 0
            segment_count = 0

            # Start persistent TTS worker
            sentence_queue = asyncio.Queue()
            worker_task = asyncio.create_task(self._tts_session_worker(sentence_queue))
            self.current_tasks.append(worker_task)

            async for chunk in run_agent_stream(text, history=self.history[:-1]):
                # -------------------------
                # SPECULATIVE FILLER (V15.0)
                # -------------------------
                if isinstance(chunk, dict):
                    if chunk.get("type") == "intent":
                        filler = chunk.get("filler")
                        if filler:
                            logger.info(f"📤 Speculative Filler: {filler}")
                            await sentence_queue.put(filler)
                    continue

                token = chunk
                full_response += token
                self.current_bot_text = full_response
                tts_buffer += token
                token_count += 1

                # TOKEN TRACE: log every 10 tokens to avoid flooding
                if token_count % 10 == 0:
                    logger.debug(f"📝 Tokens received: {token_count} | Buffer: {len(tts_buffer)} chars")

                # --- V2.0 SMART SENTENCE EXTRACTOR (Sliding Window) ---
                # We extract all complete sentences (. ! ?) from the buffer.
                # This ensures we don't split tokens mid-word and keeps intonation natural.
                while True:
                    # Look for sentence endings followed by space, newline, or end of string
                    # We avoid splitting on numbers (e.g. 1. 2.) using a negative look-behind
                    # Regex: find non-punctuation followed by [.!?] and space/newline
                    match = re.search(r'[^.!?]{10,}[.!?](\s+|$)', tts_buffer)
                    if not match:
                        break
                    
                    sentence = match.group(0)
                    # Don't split if it looks like an enumeration (e.g. "1. ")
                    if re.search(r'\b\d+\.\s*$', sentence):
                        break
                        
                    tts_buffer = tts_buffer[len(sentence):]
                    clean_segment = clean_tts_text(sentence)
                    if clean_segment.strip():
                        segment_count += 1
                        logger.info(f"📤 TTS Segment [{segment_count}]: {clean_segment[:80]}...")
                        await sentence_queue.put(clean_segment)

                # Emergency Fallback (Internal Protection)
                if len(tts_buffer) > 600:
                    # Find the last natural break (comma or space) to split
                    split_idx = max(tts_buffer.rfind(", "), tts_buffer.rfind(" "))
                    if split_idx > 100:
                        segment = tts_buffer[:split_idx+1]
                        tts_buffer = tts_buffer[split_idx+1:]
                        clean_segment = clean_tts_text(segment)
                        await sentence_queue.put(clean_segment)

            # --- FINAL BUFFER FLUSH (Vocal Excellence 2.0) ---
            # Send anything remaining in the buffer at the end of the stream
            if tts_buffer.strip():
                clean_segment = clean_tts_text(tts_buffer)
                if clean_segment.strip():
                    segment_count += 1
                    logger.info(f"📤 Final TTS Segment [{segment_count}]: {clean_segment[:80]}...")
                    await sentence_queue.put(clean_segment)

            logger.info(f"✅ LLM Stream Done | Tokens: {token_count} | Segments queued: {segment_count} | Response length: {len(full_response)} chars")
            logger.debug(f"📝 Full response: {full_response}")

            await sentence_queue.put(None) # Sentinel

            async with self.lock:
                if self.history and self.history[-1][1] == "🤔 Thinking...":
                    self.history[-1][1] = full_response
                await self.push_chat_event()

            await worker_task # Ensure all audio is played before finishing turn

        finally:
            self.bot_speaking = False
            self.tts_started = False
            self._playing_audio = False

    async def safe_put(self, item):
        try:
            self.audio_out_queue.put_nowait(item)
        except asyncio.QueueFull:
            logger.warning("⚠️ Dropping audio")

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
        
        # Cancel all background tasks
        for t in self.current_tasks:
            t.cancel()
        self.current_tasks.clear()

        # DRAIN THE AUDIO OUT QUEUE
        # This prevents old audio frames from playing when a new turn starts
        while not self.audio_out_queue.empty():
            try:
                self.audio_out_queue.get_nowait()
            except:
                break
        
        self._playing_audio = False
        self.bot_speaking = False
        self.tts_started = False
        
        # SEND STOP SIGNAL TO WEBRTC BRIDGE
        # This clears the BotAudioTrack's internal 1.5s buffer
        await self.safe_put({"type": "stop"})

    async def close(self):
        self.is_running = False
        await self.stt.close()
        logger.info("🛑 Engine closed")