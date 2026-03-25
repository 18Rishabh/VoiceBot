import uvicorn
import logging
from app.webrtc.aiortc_server import app

# Setup logger for the entry point
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("voice-kiosk")

if __name__ == "__main__":
    logger.info("🚀 Starting Production Voice Kiosk (aiortc + FastAPI)")
    uvicorn.run(app, host="0.0.0.0", port=8000)

