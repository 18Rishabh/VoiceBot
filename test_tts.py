import asyncio
import sys
from sarvamai import AsyncSarvamAI
from app.core.config import settings

async def test_sarvam():
    client = AsyncSarvamAI(api_subscription_key=settings.SARVAM_API_KEY)
    
    with open("test_tts.log", "w", encoding="utf-8") as f:
        f.write("Testing WAV 48000...\n")
        try:
            async with client.text_to_speech_streaming.connect(send_completion_event=True) as ws:
                await ws.configure(
                    target_language_code="hi-IN",
                    speaker="anushka",
                    pace=1.0,
                    speech_sample_rate=48000,
                    output_audio_codec="wav"
                )
                await ws.convert(text="hello")
                resp = await ws.recv()
                f.write(f"WAV 48000 Response: {resp.dict().get('type', '') if hasattr(resp, 'dict') else resp}\n")
        except Exception as e:
            f.write(f"WAV 48000 Exception: {type(e)} {e}\n")

if __name__ == "__main__":
    asyncio.run(test_sarvam())
