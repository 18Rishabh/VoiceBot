
# Voice Enabled Banking Kiosk Agent

Production-style modular architecture for a voice-enabled banking kiosk.

## Stack

- FastAPI (API layer + Swagger docs)
- LangGraph (agent orchestration)
- OpenAI (LLM reasoning)
- Google STT / Sarvam STT (speech recognition)
- Google TTS / Sarvam TTS (speech synthesis)

## Architecture

Mic → STT → Validation → LangGraph Agent → Tools → LLM → TTS → Speaker

## Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open Swagger:
http://localhost:8000/docs

## Modules

| Module | Purpose |
|------|------|
| audio | microphone / speaker |
| stt | speech to text |
| tts | text to speech |
| agent | LangGraph orchestration |
| tools | backend banking tools |
| llm | OpenAI client |
| validation | query validation |
| memory | conversation memory |
