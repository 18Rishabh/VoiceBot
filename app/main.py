from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.voice_api import router
from app.webrtc.webrtc_server import stream

app = FastAPI(title="Voice Banking Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# existing REST API
app.include_router(router, prefix="/voice")

# mount WebRTC
stream.mount(app, path="/rtc")


@app.get("/")
async def root():
    return {"status": "running"}