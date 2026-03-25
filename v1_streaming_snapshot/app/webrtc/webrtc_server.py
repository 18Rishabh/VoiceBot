"""
FastRTC WebRTC streaming server
"""

import numpy as np
import asyncio
import io
import soundfile as sf
import gradio as gr
from fastrtc import Stream, ReplyOnPause, AdditionalOutputs
from app.stt.sarvam_stt import SarvamSTT
from app.agent.orchestrator import run_agent_stream
from app.tts.sarvam_tts import synthesize_speech
from app.core.logger import logger
import re

# Initialize STT provider
stt_provider = SarvamSTT()

async def bank_assistant_handler(*args):
    """
    Handles WebRTC audio stream:
    1. STT (Sarvam)
    2. Agent Logic (LangGraph)
    3. TTS (Sarvam)
    """
    logger.info(f"Handler args length: {len(args)}, types: {[type(a) for a in args]}")
    audio = args[0]
    history = args[1] if len(args) > 1 and isinstance(args[1], list) else []
    
    if history is None:
        history = []
        
    data = audio[1]
    sample_rate = audio[0]
    total_samples = data.shape[-1] if hasattr(data, 'shape') else len(data)
    logger.info(f"🎤 Received audio: {total_samples} samples at {sample_rate}Hz")

    # 1. STT: Audio -> Text
    loop = asyncio.get_event_loop()
    transcript = await loop.run_in_executor(
        None, 
        stt_provider.speech_to_text, 
        audio,
        None,
        "en-IN"
    )

    if not transcript or len(transcript.strip()) == 0:
        logger.warning("No transcript generated")
        yield AdditionalOutputs(history)
        return

    logger.info(f"📝 Transcript: {transcript}")
    
    # Live update Chat UI with the User's transcript immediately
    history.append([transcript, "🤔 Thinking..."])
    yield AdditionalOutputs(history)

    # 2 & 3. Streaming LLM -> Text -> TTS chunking
    full_response_text = ""
    sentence_buffer = ""
    
    logger.info("🧠 Waiting for Agent to think and start streaming...")
    
    async for chunk in run_agent_stream(transcript, history=[]):
        full_response_text += chunk
        sentence_buffer += chunk
        
        # Live update Chat UI with the Bot response progressively
        history[-1][1] = full_response_text
        yield AdditionalOutputs(history)
        
        # Synthesize audio incrementally on sentence boundaries
        if re.search(r'[.!?\n]', chunk):
            clean_sentence = sentence_buffer.strip()
            if len(clean_sentence) > 1:
                logger.info(f"🔊 Sending sentence to Sarvam TTS pipeline: '{clean_sentence}'")
                audio_bytes = await synthesize_speech(clean_sentence)
                if audio_bytes:
                    logger.info("✅ Audio chunk received from TTS seamlessly!")
                    with io.BytesIO(audio_bytes) as bio:
                        audio_data, out_sample_rate = sf.read(bio)
                        yield (out_sample_rate, audio_data.astype(np.float32))
            sentence_buffer = ""

    # Flush the remaining sentence buffer if any text doesn't end with punctuation
    clean_sentence = sentence_buffer.strip()
    if len(clean_sentence) > 1:
        logger.info(f"🔊 Sending final chunk to Sarvam TTS pipeline: '{clean_sentence}'")
        audio_bytes = await synthesize_speech(clean_sentence)
        if audio_bytes:
            logger.info("✅ Final Audio chunk received from TTS!")
            with io.BytesIO(audio_bytes) as bio:
                audio_data, out_sample_rate = sf.read(bio)
                yield (out_sample_rate, audio_data.astype(np.float32))

    logger.info(f"🛑 Agent Response Complete: '{full_response_text}'")

# create stream
stream = Stream(
    handler=ReplyOnPause(bank_assistant_handler),
    modality="audio",
    mode="send-receive",
    additional_inputs=[gr.State([])],
    additional_outputs=[gr.Chatbot(label="Conversation History", type="messages", layout="bubble")],
    additional_outputs_handler=lambda *args: args[-1]
)