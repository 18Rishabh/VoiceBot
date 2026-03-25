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
            await self.engine.input_queue.put((16000, audio_data))
            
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
        # Reduced buffer (1.5s): prevents bloat/skipping by ensuring we don't build up a huge queue
        self._queue = asyncio.Queue(maxsize=150)
        self._timestamp = 0
        
        # Resampler: upsamples incoming audio to 48kHz for WebRTC
        self.resampler = av.AudioResampler(
            format='s16',
            layout='mono',
            rate=self.SAMPLE_RATE
        )

    def _make_silence_frame(self):
        """
        Generate a 10ms silent frame at 48kHz.
        Returned when queue is empty — keeps aiortc heartbeat alive.
        """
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
        Receives raw s16 PCM bytes, resamples to 48kHz, and chunks into
        proper 10ms (480-sample) frames for aiortc.
        
        🔥 KEY FIX: Large WAV blobs (120k samples) are split into individual
        480-sample mini-frames. Without this, aiortc receives one 7-second blob
        instead of continuous 10ms frames, causing no audio to play.
        """
        try:
            audio_data = np.frombuffer(pcm_bytes, dtype=np.int16)
            if len(audio_data) == 0:
                return
            
            # Resample from input sample_rate → 48kHz
            frame = av.AudioFrame.from_ndarray(
                audio_data.reshape(1, -1), format='s16', layout='mono'
            )
            frame.sample_rate = sample_rate
            
            # Defensive: ensure resampler matches input SR
            resampled_frames = self.resampler.resample(frame)
            for rf in resampled_frames:
                resampled = rf.to_ndarray()[0]  # Shape: (num_samples,)
                
                # 🔥 Split into 480-sample (10ms) mini-frames
                for i in range(0, len(resampled), self.FRAME_SAMPLES):
                    chunk = resampled[i : i + self.FRAME_SAMPLES]
                    
                    # Pad last chunk to full frame size
                    if len(chunk) < self.FRAME_SAMPLES:
                        chunk = np.pad(chunk, (0, self.FRAME_SAMPLES - len(chunk)))
                    
                    mini_frame = av.AudioFrame.from_ndarray(
                        chunk.reshape(1, -1), format='s16', layout='mono'
                    )
                    mini_frame.sample_rate = self.SAMPLE_RATE
                    
                    try:
                        self._queue.put_nowait(mini_frame)
                    except asyncio.QueueFull:
                        # Drop the oldest frame to make room (avoid buildup)
                        try: self._queue.get_nowait()
                        except: pass
                        try: self._queue.put_nowait(mini_frame)
                        except: pass
            
        except Exception as e:
            logger.error(f"BotAudioTrack put error: {type(e).__name__}: {e}")
    def stop(self):
        """Immediately clear the audio queue (barge-in cleanup)."""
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
        try:
            frame = await asyncio.wait_for(self._queue.get(), timeout=0.1)
        except asyncio.TimeoutError:
            return self._make_silence_frame()
        
        # Set WebRTC timing
        frame.pts = self._timestamp
        frame.time_base = Fraction(1, self.SAMPLE_RATE)
        self._timestamp += frame.samples
        
        return frame
