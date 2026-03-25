from gtts import gTTS
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
text = "What is my bank account balance?"

tts = gTTS(text=text, lang="en")

tts.save(str(BASE_DIR/"app/data/audiofiles/sample_bank_query.wav"))

print("Audio generated")