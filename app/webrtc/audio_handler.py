import asyncio
import base64
import logging
import numpy as np
import av
from aiortc import MediaStreamTrack
from fractions import Fraction

logger = logging.getLogger("voice-kiosk")

class AudioTrackHandler(MediaStreamTrack):
    """
    Inbound Audio Track handler that receives audio from the browser,
    resamples it to 16kHz and feeds it to the RealtimeEngine.
    """
    kind = "audio"

    def __init__(self, track, engine):
        super().__init__()
        self.track = track
        self.engine = engine
        self._frame_count = 0  # av.AudioFrame has no .index — use our own counter
        # Initialize resampler once for efficiency
        self.resampler = av.AudioResampler(
            format='s16',
            layout='mono',
            rate=16000
        )

    async def recv(self):
        frame = await self.track.recv()
        self._frame_count += 1
        
        if self._frame_count % 100 == 0:
            logger.info(f"🎙️ Mic Flow | frames={self._frame_count}")

        # Resample for STT (16kHz)
        resampled_frames = self.resampler.resample(frame)
        for f in resampled_frames:
            data = f.to_ndarray() 
            audio_data = data[0].astype(np.float32) / 32767.0
            try:
                self.engine.input_queue.put_nowait((16000, audio_data))
            except asyncio.QueueFull:
                try:
                    self.engine.input_queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    self.engine.input_queue.put_nowait((16000, audio_data))
                except asyncio.QueueFull:
                    logger.warning("Dropping inbound audio frame due to STT backpressure")
            
        return frame


class BotAudioTrack(MediaStreamTrack):
    """
    Outbound Audio Track - V14.4.

    🔥 KEY FIX 1: Returns silent frames when queue is empty (keeps aiortc alive).
    🔥 KEY FIX 2: Splits large WAV blobs into proper 10ms (480-sample) frames.
                  aiortc requires exact frame sizes — sending a 7-second blob breaks playback.
    """
    kind = "audio"

    SAMPLE_RATE = 48000
    FRAME_SAMPLES = 480  # 10ms @ 48kHz — aiortc/browser standard chunk size

    def __init__(self):
        super().__init__()
        # Buffer to store resampled samples until we have a full 10ms (480-sample) frame
        self._sample_buffer = np.array([], dtype=np.int16)
        
        # Audio frame queue for WebRTC
        self._queue = asyncio.Queue(maxsize=500)
        self._timestamp = 0
        self._current_sample_rate = None
        self.resampler = None
        self.on_segment_complete = None

    def _make_silence_frame(self):
        """Generate a 10ms silent frame at 48kHz."""
        silence = np.zeros(self.FRAME_SAMPLES, dtype=np.int16)
        frame = av.AudioFrame.from_ndarray(
            silence.reshape(1, -1), format='s16', layout='mono'
        )
        frame.sample_rate = self.SAMPLE_RATE
        frame.pts = self._timestamp
        frame.time_base = Fraction(1, self.SAMPLE_RATE)
        self._timestamp += self.FRAME_SAMPLES
        return frame

    async def put_audio(self, pcm_bytes: bytes, sample_rate: int = 16000):
        """
        Receives raw s16 PCM bytes, resamples to 48kHz, buffers them,
        and chunks into full 10ms (480-sample) frames for aiortc.
        """
        try:
            incoming_data = np.frombuffer(pcm_bytes, dtype=np.int16)
            if len(incoming_data) == 0:
                return
            
            # Re-initialize resampler if sample rate changes
            if self._current_sample_rate != sample_rate or self.resampler is None:
                self.resampler = av.AudioResampler(
                    format='s16', layout='mono', rate=self.SAMPLE_RATE
                )
                self._current_sample_rate = sample_rate

            # Resample from input sample_rate → 48kHz
            frame = av.AudioFrame.from_ndarray(
                incoming_data.reshape(1, -1), format='s16', layout='mono'
            )
            frame.sample_rate = sample_rate
            
            resampled_frames = self.resampler.resample(frame)
            for rf in resampled_frames:
                resampled = rf.to_ndarray()[0]
                self._sample_buffer = np.concatenate((self._sample_buffer, resampled))
                await self._drain_sample_buffer()
            
        except Exception as e:
            logger.error(f"BotAudioTrack put error: {type(e).__name__}: {e}")

    async def _drain_sample_buffer(self):
        while len(self._sample_buffer) >= self.FRAME_SAMPLES:
            chunk = self._sample_buffer[:self.FRAME_SAMPLES]
            self._sample_buffer = self._sample_buffer[self.FRAME_SAMPLES:]

            mini_frame = av.AudioFrame.from_ndarray(
                chunk.reshape(1, -1), format='s16', layout='mono'
            )
            mini_frame.sample_rate = self.SAMPLE_RATE
            await self._queue.put(mini_frame)

    async def mark_segment_end(self, segment_id: int, label: str | None = None):
        if len(self._sample_buffer) > 0:
            pad = self.FRAME_SAMPLES - len(self._sample_buffer)
            if pad > 0:
                self._sample_buffer = np.pad(self._sample_buffer, (0, pad))
            await self._drain_sample_buffer()

        await self._queue.put({
            "type": "segment_end",
            "segment_id": segment_id,
            "label": label,
        })
        logger.info(f"TTS Segment Playback Marker Queued | id={segment_id} | label={label}")

    def stop(self):
        """Immediately clear the audio queue (barge-in cleanup)."""
        self._sample_buffer = np.array([], dtype=np.int16)
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except:
                break

    async def recv(self):
        """
        Returns the next 10ms audio frame.
        Returns silence if queue is empty — keeps aiortc connection alive.
        """
        while True:
            try:
                frame = await asyncio.wait_for(self._queue.get(), timeout=0.1)
            except asyncio.TimeoutError:
                return self._make_silence_frame()

            if isinstance(frame, dict) and frame.get("type") == "segment_end":
                segment_id = frame.get("segment_id")
                label = frame.get("label")
                logger.info(f"TTS Segment Played | id={segment_id} | label={label}")
                if self.on_segment_complete:
                    maybe_awaitable = self.on_segment_complete(segment_id, label)
                    if asyncio.iscoroutine(maybe_awaitable):
                        await maybe_awaitable
                continue

            break
        
        # Set WebRTC timing
        frame.pts = self._timestamp
        frame.time_base = Fraction(1, self.SAMPLE_RATE)
        self._timestamp += frame.samples
        
        return frame
