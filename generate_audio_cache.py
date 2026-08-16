import os
from gtts import gTTS
import subprocess

OUTPUT_DIR = "app/static/audio"

PHRASES = {
    "anything_else": "Is there anything else I can help you with?",
    "security_disclaimer": "Remember, ICICI Bank never asks for your PIN or OTP.",
    "fetching_data": "One moment, please. I am fetching that information for you.",
    "greeting": "Welcome to ICICI Bank. How can I help you today?",
}

def generate_cache():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

    for name, text in PHRASES.items():
        print(f"🎙️ Generating: {name}...")
        try:
            # 1. Generate MP3 with gTTS
            temp_mp3 = f"{OUTPUT_DIR}/{name}.mp3"
            tts = gTTS(text=text, lang='en')
            tts.save(temp_mp3)

            # 2. Convert to 24kHz Mono RAW PCM (s16le)
            output_raw = f"{OUTPUT_DIR}/{name}.raw"
            subprocess.run([
                "ffmpeg", "-y", "-i", temp_mp3, 
                "-f", "s16le", "-acodec", "pcm_s16le", 
                "-ar", "24000", "-ac", "1", output_raw
            ], check=True, capture_output=True)

            os.remove(temp_mp3)
            print(f"✅ Saved to {output_raw}")

        except Exception as e:
            print(f"❌ Failed to generate {name}: {e}")

if __name__ == "__main__":
    generate_cache()
