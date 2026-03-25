# 🧊 SILICON MODE V12.4 - STABLE SNAPSHOT

This version represents the "Golden State" of the Voice AI Kiosk. It combines high-fidelity 24kHz audio, resilient STT/TTS streaming, and a production-grade barge-in system.

## 🚀 Key Features Architected

| Feature | Logic | Impact |
| :--- | :--- | :--- |
| **Unified PCM Pipe** | Raw `s16` bytes from TTS -> Browser. | Zero pops, low CPU, bit-perfect audio. |
| **Smart Splitter V12.4** | Regex-aware splitting (ignores list indices like `1. `). | Natural sentence flow, no skipping. |
| **VAD-STT Synergy** | 200ms VAD gate + 3-word STT filter. | Responsive barge-in; ignores digital echoes. |
| **Flush & Pre-Roll** | `ws.flush()` + 160ms sentence jitter buffer. | Instant starts; ultra-stable first words. |
| **Missing Sentences** | Always-on STT with queue-draining on Speech-End. | 100% transcript reliability. |

---

## 🛠️ Core Logic Reference

### 1. The Gated Barge-in (realtime_stream_handler.py)
```python
# VAD confirm (200ms)
if self._vad_barge_in_count >= 10:
    await self.cancel_all()
    self.bot_speaking = False

# OR STT confirm (3+ words + Grace Period)
if self.bot_speaking and len(partial_text.split()) >= 3 and (now - self._tts_start_time > 1.0):
    await self.cancel_all()
    self.bot_speaking = False
```

### 2. The Smart Sentence Splitter (realtime_stream_handler.py)
```python
# V12.4 Splitting Regex
if any(e in token for e in (". ", "! ", "? ", "\n")):
    # Avoid splitting if buffer ends in a single digit + dot (e.g. " 1. ")
    match_enum = re.search(r"\b\d+\.\s*$", tts_buffer)
    if not match_enum:
        clean_segment = clean_tts_text(tts_buffer)
        if len(clean_segment.strip()) > 1:
            await sentence_queue.put(clean_segment)
            tts_buffer = ""
```

### 3. The Jitter Buffer & Flush (realtime_stream_handler.py)
```python
await ws.convert(text)
await ws.flush()  # Force server output

pre_roll_size = 8000 # ~160ms buffer
if not pre_roll_complete:
    pre_roll_buffer += chunk
    if len(pre_roll_buffer) >= pre_roll_size:
        await self.safe_put((24000, pre_roll_buffer))
        pre_roll_complete = True
```

---

## 📝 Usage Notes
- **VAD Level**: Recommended at Level 2 for noisy environments, Level 1 for quiet kiosks.
- **Echo Cancellation**: Ensure `echoCancellation: true` remains in `index.html`.
- **Latency**: First-Audible latency should now hover between **400ms-700ms** depending on LLM token speed.
