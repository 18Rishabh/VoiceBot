import asyncio
import json
import logging
import uuid
import os
import io
import soundfile as sf
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration, RTCIceServer
from .audio_handler import AudioTrackHandler, BotAudioTrack
from ..streaming.realtime_stream_handler import RealtimeEngine

# -------------------------
# Production Logger
# -------------------------
logger = logging.getLogger("voice-kiosk")
app = FastAPI(title="Sarvam Voice AI Kiosk | V12.2 Silicon Mode")

# Track active peer connections for cleanup
pcs = set()

# -------------------------
# Frontend Static Servo
# -------------------------
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")
if not os.path.exists(FRONTEND_DIR):
    os.makedirs(FRONTEND_DIR)

@app.get("/")
async def get():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse("<h1>Frontend Missing</h1>", status_code=404)
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())

# -------------------------
# Swagger/REST Test Upload
# -------------------------
@app.post("/test/upload")
async def test_upload(file: UploadFile = File(...)):
    """
    Validates the RealtimeEngine using a standard .wav file.
    """
    try:
        content = await file.read()
        with io.BytesIO(content) as bio:
            data, sr = sf.read(bio)
            
        if len(data.shape) > 1:
            data = data.mean(axis=1) # Mono
        
        engine = RealtimeEngine()
        await engine.start()
        
        # Feed chunk by chunk (100ms)
        chunk_size = 1600 
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i+chunk_size]
            await engine.input_queue.put((sr, chunk.astype(np.float32)))
            await asyncio.sleep(0.1) 
            
        # Drain results
        await asyncio.sleep(2)
        history = engine.history.copy()
        await engine.close()
        
        return JSONResponse(content={"status": "success", "history": history})
    except Exception as e:
        logger.error(f"Test upload failure: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})

# -------------------------
# Production WebRTC Signaling
# -------------------------
@app.websocket("/ws")
async def signaling(websocket: WebSocket):
    await websocket.accept()
    
    # ICE Config: STUN for network traversal
    pc = RTCPeerConnection(
        configuration=RTCConfiguration(
            iceServers=[RTCIceServer(urls=["stun:stun.l.google.com:19302"])]
        )
    )
    pcs.add(pc)
    
    engine = RealtimeEngine()
    bot_track = BotAudioTrack()
    engine.audio_track = bot_track
    bot_track.on_segment_complete = engine.mark_segment_played
    
    logger.info(f"🆕 Silicon Session Started | PeerConnections: {len(pcs)}")

    @pc.on("icegatheringstatechange")
    def on_icegatheringstatechange():
        logger.info(f"🌐 ICE Gathering State: {pc.iceGatheringState}")

    @pc.on("iceconnectionstatechange")
    def on_iceconnectionstatechange():
        logger.info(f"🧊 ICE Connection State: {pc.iceConnectionState}")

    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        logger.info(f"📈 WebRTC Connection State: {pc.connectionState}")
        if pc.connectionState in ["failed", "closed"]:
            await cleanup(f"WebRTC {pc.connectionState}")

    async def cleanup(reason="Unknown"):
        """Unified cleanup with multi-call protection."""
        if pc in pcs:
            pcs.discard(pc)
            try:
                await pc.close()
                await engine.close()
                logger.info(f"🧹 Session Cleanup Complete | Reason: {reason}")
            except: pass

    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            logger.info("🎙️ Mic Track Registered [Browser -> Server]")
            print("🎙️ [DEBUG] Mic Track Registered - Creating track_loop", flush=True)
            handler = AudioTrackHandler(track, engine)
            
            async def track_loop():
                print("🎙️ [DEBUG] track_loop STARTED", flush=True)
                logger.info("🎙️ Mic Track Loop Starting...")
                try:
                    # Wait for engine to be fully running (up to 10 seconds)
                    for i in range(100):
                        if engine.is_running: break
                        if i % 10 == 0:
                            print(f"⏳ [DEBUG] Waiting for engine... ({i/10:.0f}s)", flush=True)
                        await asyncio.sleep(0.1)
                    
                    if not engine.is_running:
                        print("❌ [DEBUG] Engine never started! Aborting track loop.", flush=True)
                        logger.error("❌ Mic Track: Engine never started. Aborting.")
                        return
                    
                    print("✅ [DEBUG] Engine running! Starting mic receive loop.", flush=True)
                    logger.info("🎙️ Mic Track Connected — Audio Flowing [Browser -> Server]")
                    
                    frame_count = 0
                    while True:
                        await handler.recv()
                        frame_count += 1
                        if frame_count == 1:
                            print("🎙️ [DEBUG] First mic frame received!", flush=True)
                        elif frame_count % 200 == 0:
                            print(f"🎙️ [DEBUG] Mic frames flowing: {frame_count}", flush=True)
                            
                except Exception as e:
                    # ALWAYS log at ERROR level so we can see what's going wrong
                    print(f"❌ [DEBUG] track_loop EXCEPTION: {type(e).__name__}: {e}", flush=True)
                    logger.error(f"❌ Track loop error: {type(e).__name__}: {e}")
                    if "MediaStreamError" in str(type(e).__name__) or "connection" in str(e).lower():
                        await cleanup("Mic Track Disconnected")
            
            asyncio.create_task(track_loop())

    try:
        while True:
            # Handle WebRTC SDP exchange
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data["type"] == "offer":
                logger.info("📡 Received SDP Offer from Client")
                offer = RTCSessionDescription(sdp=data["sdp"], type=data["type"])
                await pc.setRemoteDescription(offer)
                
                # Add Bot's optimized 48kHz track
                pc.addTrack(bot_track)
                
                # 🔥 FIX 2: Start Engine BEFORE ICE gathering & SDP Answer
                # This ensures engine is ready when Mic track arrives.
                asyncio.create_task(engine.start())
                logger.info("🚀 Engine starting (async, pre-SDP)...")
                
                answer = await pc.createAnswer()
                await pc.setLocalDescription(answer)
                
                # Wait for ICE gathering to complete (Non-trickle)
                logger.info("⏳ Waiting for Server ICE Gathering...")
                while pc.iceGatheringState != 'complete':
                    await asyncio.sleep(0.05)
                logger.info("✅ Server ICE Gathering Complete")
                
                logger.info("📡 Sending SDP Answer to Client")
                await websocket.send_text(json.dumps({
                    "type": pc.localDescription.type,
                    "sdp": pc.localDescription.sdp
                }))
                
                # -------------------------
                # SILICON BRIDGE
                # -------------------------
                async def bridge_loop():
                    try:
                        # Wait for engine to be running (started above)
                        for _ in range(100):
                            if engine.is_running: break
                            await asyncio.sleep(0.1)
                        
                        logger.info("🚀 Bridge Heartbeat Started")
                        
                        while True:
                            item = await engine.audio_out_queue.get()
                            if item is None: break

                            if isinstance(item, tuple): # Audio output
                                sr, audio_data = item
                                if isinstance(audio_data, bytes):
                                    # Unified Pipe: data is already PCM bytes
                                    pcm_bytes = audio_data
                                else:
                                    # Fallback for old float32 logic if any
                                    pcm_bytes = (audio_data * 32767).astype(np.int16).tobytes()
                                
                                await bot_track.put_audio(pcm_bytes, sample_rate=sr)
                            
                            elif isinstance(item, dict): # Push-based event
                                if item.get("type") == "stop":
                                    bot_track.stop()
                                elif item.get("type") == "segment_end":
                                    await bot_track.mark_segment_end(
                                        item["segment_id"],
                                        item.get("label")
                                    )
                                else:
                                    await websocket.send_text(json.dumps(item))
                                    logger.debug("💬 Chat history pushed to UI")

                    except WebSocketDisconnect:
                        logger.info("📤 Bridge: WebSocket disconnect")
                    except Exception as e:
                        logger.error(f"🚨 Bridge error: {e}")
                    finally:
                        await cleanup("Bridge Loop Exit")
                            
                asyncio.create_task(bridge_loop())
                
    except WebSocketDisconnect:
        logger.info("🔌 Signaling WebSocket closed")
    except Exception as e:
        logger.error(f"💥 Signaling error: {e}")
    finally:
        await cleanup()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
