"""
Voice query API.
"""


from fastapi import APIRouter, UploadFile, File, Form
import tempfile
import json
import os
import soundfile as sf
from app.stt.sarvam_stt import SarvamSTT
from app.agent.orchestrator import run_agent
from app.tts.sarvam_tts import synthesize_speech
# from app.agent.greeting_handler import handle_greeting
from pathlib import Path
from app.core.logger import logger
logger.info("Running agent")

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parents[2]
stt_provider = SarvamSTT()

@router.post("/query")
async def voice_query(audio: UploadFile = File(...), history: str = Form("[]")):
     # parse history
    try:
        history_list = json.loads(history)
    except Exception:
        history_list = []

     # save uploaded audio temporarily
    temp_audio = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    temp_audio.write(await audio.read())
    temp_audio.close()

    audio_path = temp_audio.name
    logger.info(f"Saved temp audio: {audio_path}")
    
    # read via soundfile for new SarvamSTT signature
    data, sample_rate = sf.read(audio_path)
    
    # run stt in thread because it is blocking
    import asyncio
    loop = asyncio.get_event_loop()
    transcript = await loop.run_in_executor(None, stt_provider.speech_to_text, (sample_rate, data), None, "en-IN")
    
    os.unlink(audio_path)
    logger.info(f"Transcript length: {len(transcript) if transcript else 0}")
    
    #greeting detection
    # greeting_response = handle_greeting(transcript)
    greeting_response = None
    
    logger.info(f"Greeting response: {greeting_response}")
    if greeting_response:
        response=greeting_response
    else:
        response = await run_agent(transcript, history=history_list)
    logger.info(f"Response: {response}")

    audio = await synthesize_speech(response)
    if audio:
        
        logger.info(f"Audio generated: {len(audio)} bytes")
    return {
        "transcript": transcript,
        "response": response,
        "audio": audio
    }