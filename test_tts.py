import asyncio
import sys
import base64
from sarvamai import AsyncSarvamAI
from sarvamai.types import AudioOutput
from app.core.config import settings

async def test_sarvam_comprehensive():
    client = AsyncSarvamAI(api_subscription_key=settings.SARVAM_API_KEY)
    
    test_cases = [
        {"rate": 48000, "text": "hello"},
        {"rate": 24000, "text": "Your balance is 12,345 rupees. Would you like to check your last three transactions?"}
    ]
    
    with open("test_tts.log", "w", encoding="utf-8") as f:
        for case in test_cases:
            rate = case["rate"]
            text = case["text"]
            f.write(f"\n--- Testing {rate}Hz | Text: {text} ---\n")
            print(f"Testing {rate}Hz...")
            
            try:
                # Use bulbul:v3 as it's the production model
                async with client.text_to_speech_streaming.connect(
                    model="bulbul:v3",
                    send_completion_event=True
                ) as ws:
                    await ws.configure(
                        target_language_code="en-IN",
                        speaker="ritu",
                        pace=1.0,
                        speech_sample_rate=rate,
                        output_audio_codec="wav"
                    )
                    await ws.convert(text=text)
                    
                    # CRITICAL: Flush as seen in app/streaming/tts_ws.py
                    try:
                        await ws.flush()
                        print("Sent flush signal")
                    except:
                        pass
                    
                    chunks_received = 0
                    async for message in ws:
                        if isinstance(message, AudioOutput):
                            chunks_received += 1
                            if chunks_received == 1:
                                f.write(f"First chunk received: {len(message.data.audio)} bytes\n")
                                print(f"Received first chunk: {len(message.data.audio)} bytes")
                        elif hasattr(message, "data") and getattr(message.data, "event_type", None) == "final":
                            f.write("Final event received\n")
                            break
                    
                    f.write(f"Total chunks: {chunks_received}\n")
                    print(f"✅ {rate}Hz Success | Chunks: {chunks_received}")
                    
            except Exception as e:
                f.write(f"Exception: {type(e)} {e}\n")
                print(f"❌ {rate}Hz Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_sarvam_comprehensive())
